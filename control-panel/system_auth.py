"""Native Armbian account policy, called only by the privileged helper."""
import ctypes as C
import grp
import os
from pathlib import Path
import pwd
import re
import subprocess

USERNAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\$?", re.ASCII)
PAM_SERVICE = b"login"
PAM_DISALLOW_NULL_AUTHTOK = 1


class Message(C.Structure):
    _fields_ = [("style", C.c_int), ("text", C.c_char_p)]


class Response(C.Structure):
    _fields_ = [("text", C.c_void_p), ("status", C.c_int)]


Conversation = C.CFUNCTYPE(
    C.c_int, C.c_int, C.POINTER(C.POINTER(Message)), C.POINTER(C.POINTER(Response)), C.c_void_p
)


class Conv(C.Structure):
    _fields_ = [("callback", Conversation), ("data", C.c_void_p)]


def pam_check(username, password=None):
    pam = C.CDLL("libpam.so.0")
    libc = C.CDLL(None)
    libc.calloc.argtypes = (C.c_size_t, C.c_size_t)
    libc.calloc.restype = C.c_void_p
    libc.strdup.argtypes = (C.c_char_p,)
    libc.strdup.restype = C.c_void_p
    libc.free.argtypes = (C.c_void_p,)
    libc.free.restype = None
    pam.pam_start.argtypes = (C.c_char_p, C.c_char_p, C.POINTER(Conv), C.POINTER(C.c_void_p))
    for operation in (pam.pam_authenticate, pam.pam_acct_mgmt, pam.pam_end):
        operation.argtypes = (C.c_void_p, C.c_int)

    @Conversation
    def respond(count, messages, output, _):
        if not 0 < count <= 32:
            return 19  # PAM_CONV_ERR
        answers = []
        for index in range(count):
            style = messages[index].contents.style
            if style == 1 and password is not None:  # PAM_PROMPT_ECHO_OFF
                answers.append(password)
            elif style in (3, 4):  # PAM_ERROR_MSG / PAM_TEXT_INFO
                answers.append(None)
            else:
                return 19
        memory = libc.calloc(count, C.sizeof(Response))
        if not memory:
            return 5  # PAM_BUF_ERR
        responses = C.cast(memory, C.POINTER(Response))
        for index, answer in enumerate(answers):
            if answer is not None:
                responses[index].text = libc.strdup(answer)
                if not responses[index].text:
                    for previous in range(index):
                        libc.free(responses[previous].text)
                    libc.free(memory)
                    return 5
        output[0] = responses
        return 0

    handle = C.c_void_p()
    result = pam.pam_start(PAM_SERVICE, username.encode("ascii"), C.byref(Conv(respond, None)), C.byref(handle))
    if result:
        return False
    try:
        if password is not None:
            result = pam.pam_authenticate(handle, PAM_DISALLOW_NULL_AUTHTOK)
        if result == 0:
            result = pam.pam_acct_mgmt(handle, PAM_DISALLOW_NULL_AUTHTOK)
        return result == 0
    finally:
        pam.pam_end(handle, result)


def authorized(username, password=None):
    if not isinstance(username, str) or not USERNAME.fullmatch(username):
        return False
    try:
        account = pwd.getpwnam(username)
        admin_group = grp.getgrnam("sudo").gr_gid
        uid_min = 1000
        for line in Path("/etc/login.defs").read_text().splitlines():
            fields = line.split("#", 1)[0].split()
            if len(fields) == 2 and fields[0] == "UID_MIN":
                uid_min = max(1, int(fields[1]))
        shells = Path("/etc/shells").read_text().splitlines()
        if (account.pw_name != username or account.pw_uid < uid_min or admin_group not in
                os.getgrouplist(username, account.pw_gid) or account.pw_shell not in shells or
                Path(account.pw_shell).name in {"false", "nologin"} or not os.access(account.pw_shell, os.X_OK) or
                Path("/etc/nologin").exists() or Path("/run/nologin").exists()):
            return False
        # PAM account checks need not reject password locks. Query Shadow's
        # status utility in the helper and consume only its status field.
        status = subprocess.run(
            ["/usr/bin/passwd", "-S", "--", username], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3, check=True,
            env={"LC_ALL": "C"},
        ).stdout.split()
        return len(status) >= 2 and status[1] == b"P" and pam_check(username, password)
    except (KeyError, ValueError, OSError, subprocess.SubprocessError):
        return False


def preflight():
    for name in ("login", "common-auth", "common-account"):
        if not Path("/etc/pam.d", name).is_file():
            return False
    C.CDLL("libpam.so.0")
    return any(authorized(account.pw_name) for account in pwd.getpwall())


if __name__ == "__main__":
    if not preflight():
        raise SystemExit("PAM login requires an active local sudo account with a usable password")
