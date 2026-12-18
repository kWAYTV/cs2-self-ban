![Steam profile showing 0 hours on record and 1 game ban](assets/header.png)

# Counter-Strike 2 self-ban

I don't know why anyone would ever want this, but here you go.

A tiny 100% vibe-coded Python script that sends one empty GC9144 message on your own Steam account. For some reason, this will get your account permanently banned from CS2 after about 30 minutes.

**This will permanently ban you from playing CS2 on VAC-secured servers. Use a disposable account.**

CS2 bans have never been proven to follow players to different accounts. However, use caution, no guarantees.

You'll need Python 3.11+. Keep CS2 closed, then run

```sh
python -m pip install -r requirements.txt
python ban_me.py
```

Enter your Steam login and follow any Steam Guard prompts. The message sends automatically after login and initial account checks.

[WTFPL](LICENSE). Do what the fuck you want to.
