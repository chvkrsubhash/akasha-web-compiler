# Akasha online compiler

Write and run [Akasha](https://github.com/chvkrsubhash/akasha-pc-) in the browser.

Programs run on the server in a sandbox. They cannot reach files, environment variables or the network, and they
stop after 5 seconds, 100,000 characters of output, or too much memory.

## Put it online

Import this repository in Vercel and deploy. There is nothing to configure and no environment variable to set.
To keep one visitor from using up your plan, add a rate limit for `/api/*` under Firewall in the Vercel project.

## Change it

`api/akasha` and `public` are copies. Change them in `akasha-pc-`, then run this there:

    python tools/sync_web.py ../akasha-web-compiler

To try it on your own computer, run `python akasha.py web` in `akasha-pc-`.
