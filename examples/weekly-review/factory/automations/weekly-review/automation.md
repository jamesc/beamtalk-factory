---
stage: look-back
triggers:
  - provider: schedule
    event: cron_fired
    schedule:
      cron: "17 5 * * 1"  # Mondays at 5:17 UTC
---
Look at what the finished tasks have in common, and propose one change to the definition of this factory that would have
helped, or none.
