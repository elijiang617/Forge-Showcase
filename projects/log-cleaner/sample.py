"""An invented log for practice. Every token, name and address in it is made up here and opens nothing."""

FAKE = {  # put together here, so that no search for leaked secrets finds a real-looking one in this file
    "github": "gh" + "p_" + "FAKE" * 9,
    "service": "s" + "k-" + "example-" * 4 + "0000",
    "cloud": "AK" + "IA" + "EXAMPLE0" * 2,
    "jwt": "ey" + "JhbGciOiJub25lIn0" + ".ey" + "JzdWIiOiJub2JvZHkifQ" + ".c2lnbmF0dXJl",
    "password": "correct-horse-battery",
    "random": "Zk3" + "q9XwT7bLm2VrY8pNc4Hs6Jd",
}

LOG = f"""2026-12-30 09:14:02 INFO  Tower builder 1.2.3.4 started, commit 9fceb02d0ae598e95dc970b74767f19372d61af8
2026-12-30 09:14:02 INFO  Settings read from C:\\Users\\mira.sample\\Documents\\tower\\settings.json
2026-12-30 09:14:03 DEBUG Listening on 127.0.0.1:8080
2026-12-30 09:14:05 INFO  Sign-in of mira.sample@mail.example from 203.0.113.24
2026-12-30 09:14:05 DEBUG Authorization: Bearer {FAKE['jwt']}
2026-12-30 09:14:06 DEBUG POST /upload?name=door.png&token={FAKE['random']}&size=20
2026-12-30 09:14:06 DEBUG {{"user": "mira.sample@mail.example", "password": "{FAKE['password']}", "remember": true}}
2026-12-30 09:14:07 WARN  Backup to ftp://backup:{FAKE['password']}@files.example/tower was slow
2026-12-30 09:14:09 ERROR GITHUB_TOKEN={FAKE['github']} was refused
2026-12-30 09:14:09 ERROR   File "C:\\Users\\mira.sample\\Documents\\tower\\upload.py", line 41, in send
2026-12-30 09:14:10 INFO  Tried again for tom.invented@mail.example, called +1 555 0100 199
2026-12-30 09:14:12 INFO  Password check passed. Token count: 1834
2026-12-30 09:14:15 INFO  Saved /home/tom/tower/save-07.dat in 0.31 s
"""
