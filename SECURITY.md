# Security

This project is a local art piece. It calls no external services, has no accounts, and knows nothing about the person using it.

## Rendering

The `render` and `docs` commands take only a seed and a number of generations and write PNG files and one CSV file of measures to the chosen directory. Generated PNG files contain only the `IHDR`, `IDAT` and `IEND` chunks, with no text or metadata. Nothing is read from disk or from the network.

## What the viewer stores

One lineage of copies, in memory. It is computed from the seed given on the command line, is never written to disk and is lost when the server stops. The server sets no cookies, does not read or store IP addresses, user agents or referrers, and writes no request log: the standard request logging is disabled.

## Network

The viewer binds to `127.0.0.1` by default, so it is reachable only on the same machine. Binding to another address is possible but warned against.

Requests whose `Host` header is not the address the server listens on are refused, which protects against DNS rebinding.

## HTTP surface

The viewer is read-only. It accepts no input other than the path.

- `GET /` shows the original.
- `GET /g/N` shows generation N, from 0 to the last generation, with its measures and links to the others.
- `GET /measures` shows the measures over all generations once the last copy is drawn.
- `GET /style.css` serves the stylesheet.

`HEAD` is accepted on the same paths. There are no forms, and `POST`, `PUT`, `DELETE` and every other method return 405. Paths are matched exactly; query strings, numbers with leading zeros, paths longer than 32 characters and anything else return 404. While copies are still being drawn, a page that is not ready yet says so and reloads itself with a `meta` refresh.

Every response carries `Content-Security-Policy: default-src 'none'; style-src 'self'; img-src data:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'`, which also forbids all scripts, along with `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy` and `Cross-Origin-Resource-Policy` set to `same-origin`, a restrictive `Permissions-Policy`, and `Cache-Control: no-store`. The server header does not reveal the Python version. All values placed in pages are numbers or fixed strings and are HTML-escaped.

## Reporting

Please report security issues privately through the repository's security advisory page rather than in a public issue.
