# Throwaway: a live page as an actor (BT-7293)

**Not to be merged.** It answers one question: can Phoenix LiveView's own JavaScript client, unchanged, show a page that is a Beamtalk actor? The design is in the issue.

- `src/live_page.bt`: the page as an actor; `src/stage_page.bt`: the example
- `src/live_connection.bt`: what Phoenix's client expects of a server
- `src/small_connection.bt`, `check/small.js`: the same page with a client of our own on idiomorph, to compare
- `stage_strip`, `stage_part`, `html`, `excerpt`: copies from `src/dashboard`; the strip's `<details>` has one attribute more

```bash
check/fetch.sh                 # the scripts of others, from npm; they aren't in the repository
beamtalk build && beamtalk test
check/serve.sh                 # port 4173
node check/page.js             # or: node check/page.js small
node check/edges.js            # or: node check/edges.js small
node check/origin.js
node check/load.js             # 100 open pages
```

`page.js stay` waits for the service to be restarted. `page.js` changes `src/stage_page.bt` for the reloads and puts it back.
