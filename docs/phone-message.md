# A message to the phone when Willow needs you

The design for BT-7424. Facts about other services are from their own pages, read on 2026-12-29 ([sources](#sources)). It was decided to
take web push, with an Android phone and Chrome first, and to have only "Willow needs you" on the lock screen. Built so far: steps 1a and 1b. How to use it is in the README, under
[Messages to your phone](../README.md#messages-to-your-phone). The test message was tried with one Android
phone and Chrome, on 2026-12-29, and arrived. Whether messages stay reliable over days and with the phone asleep is still open.

## The recommendation

**Willow sends the message itself, by web push from its own pages, which you put on the home screen of the phone.** It needs no
further account, app or payment, and Apple or Google passes on a message that it can't read. If that turns out to be unreliable on your
phone, take Pushover, which is made for this and costs $5 once.

| | You set up | Others can read | Cost | If it is down |
|---|---|---|---|---|
| **Web push** | Willow on the home screen, one button. iPhone: iOS 16.4 or later [1] | Apple, Google or Mozilla: when something was sent to this phone, and how long it is. The text is encrypted [2] | nothing | Willow tries again. For a phone that is off, Apple keeps a message for up to 30 days [3] |
| **ntfy.sh** | the app, and a topic with a name nobody can guess | ntfy, and whoever knows the topic: all of it [4] | nothing up to 250 messages a day [4] | no message, or a late one |
| **ntfy on your server** | one more service in the tailnet | ntfy.sh, which an iPhone needs in between: a checksum and a number [5] | nothing | the same. Without Tailscale connected, an iPhone shows only "New message" [5] |
| **Pushover** | an account, the app, two keys | when you get messages; not the text, if Willow encrypts it [6] | $4.99 once per platform [6] | the same |
| **E-mail** | an account that may send | both mail services: all of it | mostly nothing | late, or in the spam folder |
| **Linear** | a second account for Willow: Linear sends nothing for what you did yourself [7], and your key counts as you | Linear: all of it | perhaps a seat | no message. A task without an issue has no place for one |
| **GitHub** | an account for Willow that mentions you [8] | whoever can read the repository | nothing | no message. Questions before the pull request have no place |
| **Webhook** (Slack, Discord) | an address from there | that service: all of it | nothing | no message |

**Web push works with an address that only exists in the tailnet.** Your server sends the message to Apple or Google over the internet, and they
bring it to the phone. The phone needs Tailscale to switch messages on and to open the link, not to get the message.

**Its weak side is the iPhone.** It works only from the home screen, and an icon that you have already must be deleted and added again. A message can't be taken back unseen, as
Apple withdraws the right to send if one shows nothing [3], and a new one doesn't reliably replace the old one (a bug that is open since 2023 [9]).

## What is in a message

> **Willow needs you**
> Tap to open your inbox.

A tap opens the inbox, only in your tailnet and only with your login. If it was answered meanwhile, the page says so.

- **Never in it:** the text of an issue or a question, code, output, names of keys, repositories and branches.
- **Can be switched on:** `kind` adds what for and how many (*Approve push*, *2 things need you*); `title` adds the title of the task too. Only the phone can read
  that, but it stands on the lock screen, and the title comes from whoever wrote the issue.
- **You can't answer in the message.** Who approves should have seen the plan.

## When one is sent

What is new in the inbox is the reason, so the phone and the inbox agree.

| Sent | Not sent |
|---|---|
| a push to approve, a question of a task or a mission | a task starts, moves on, is merged or done |
| a task is stuck, has failed or has reached its limit | a task that you paused yourself |
| the token limit for all tasks is reached | 80% of it is used |
| the definition is refused, a program or key is missing, the disk is nearly full, the backup failed | what Willow tries again by itself |
| the service is down for 5 minutes, and once more when it is back | a restart, an update, `systemctl stop` |

- **Two minutes first.** What you answer in that time isn't sent, and what else comes becomes the same message. After a message there is none for 15 minutes.
- **Quiet hours,** if you set them. When they end, there is one message if something still waits.
- **A reminder** after 4 hours without an answer, then one each day.
- **Once it is answered,** no reminder comes, and a message that the phone hasn't got yet expires after 12 hours (three days as long as there are no reminders, as else a phone that is off for a day would never get one). One that it shows stays until you swipe it away;
  whether opening Willow can clear it has to be tried.
- **A restart sends nothing twice,** as Willow keeps on disk what it has sent.

**A service that is down can't say so.** The timer that looks at the disk each minute runs without it, and would send this message. If the whole server
is off, only somebody outside can notice: Healthchecks.io does it for nothing. The server calls an address there every few minutes, and you get an e-mail when the calls stop [10]. It learns
the server's internet address and when it was up. Off by default.

An expired key shows only once a task gets stuck on it, as today.

## Setting it up

On the server, once the dashboard is on the phone (`sudo factory-server remote`). These commands are new:

```bash
sudo factory-server phone   # makes the key for signing, restarts, shows an address that ends in /phone
```

On the phone, with Tailscale connected: open that address in Chrome, tap *Send messages to this phone*, and allow it. On an iPhone, first delete an older icon, add the page to the home screen in Safari, and open Willow from there. Then on the server:

```bash
willow phone test           # sends "Willow can reach this phone" now
willow phone                # which phones get messages, and when the last one was accepted
```

Settings, in `/etc/factory/factory.env`, then `sudo systemctl restart factory`:

```bash
FACTORY_PHONE_QUIET=22:00-07:00   # by the server's clock; `timedatectl` shows its time zone
FACTORY_PHONE_TEXT=kind           # little (default), kind or title
```

`sudo factory-server phone off` ends it and forgets the phones. The key is kept with [the others](server.md#where-things-are), and no agent is given it. Until agents run in containers
one could read it all the same, and send you a false message. It could answer your questions already, so that adds little.

## Steps

| | Step | Size |
|---|---|---|
| 1a | The page, the key and `willow phone test`. **Then you try it for some days.** If it isn't reliable, Pushover takes its place | M |
| 1b | "Willow needs you", two minutes after something new is in the inbox. With 1a this is **the smallest that helps**; for quiet hours the phone's *Do Not Disturb* has to do | M |
| 2 | 15 minutes between messages, quiet hours, reminders | S |
| 3 | The service is down, and is back | S |
| 4 | `kind` and `title` | S |
| 5 | The call to Healthchecks.io | S |

No new package is needed: Erlang's `crypto` has the key exchange, the cipher and the signature (tried), and `beamtalk-http` sends. Willow sends only to the push services of Apple,
Google and Mozilla, whatever a browser names, and signs with the address of this repository as contact, not with your e-mail.

## What was decided

1. **Android first**, with web push. iPhones stay possible.
2. **Only "Willow needs you"** on the lock screen. `kind` and `title` are for later.
3. **Quiet hours are a setting**, off by default.
4. **A reminder after 4 hours, then daily.**
5. **Still open: may Healthchecks.io know when your server is up?** Else a server that is off stays unnoticed.

## Sources

1. [WebKit: Web Push for Web Apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/)
2. [RFC 8291: Message Encryption for Web Push](https://www.rfc-editor.org/rfc/rfc8291.html), section 7 for what stays visible
3. [Apple: Sending web push notifications](https://developer.apple.com/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers)
4. [ntfy: Publishing](https://docs.ntfy.sh/publish/) and [Privacy](https://docs.ntfy.sh/privacy/)
5. [ntfy: iOS instant notifications](https://docs.ntfy.sh/config/#ios-instant-notifications) and [Known issues](https://docs.ntfy.sh/known-issues/)
6. [Pushover: API](https://pushover.net/api) and [Pricing](https://pushover.net/pricing)
7. [Linear: Notifications](https://linear.app/docs/notifications). That your key counts as you is a conclusion, not from there
8. [GitHub: Configuring notifications](https://docs.github.com/en/account-and-profile/managing-subscriptions-and-notifications-on-github/setting-up-notifications/configuring-notifications)
9. [WebKit bug 258922](https://bugs.webkit.org/show_bug.cgi?id=258922), last comments of July 2026
10. [Healthchecks.io: Documentation](https://healthchecks.io/docs/) and [Pricing](https://healthchecks.io/pricing/)

The rows for e-mail and webhooks are general; no single service was looked up.
