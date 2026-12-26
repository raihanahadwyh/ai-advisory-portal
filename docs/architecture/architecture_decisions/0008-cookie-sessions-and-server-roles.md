# ADR 0008: Signed cookie sessions with roles checked on the server

**Status:** Accepted. In use.
**Date:** 26 December 2026

## Context and problem

Two roles share one website. A public user must not reach document management or logs, whatever the browser sends.

## Requirements

R13, R14, R15, R18.

## Alternatives considered

Token in browser storage; server-stored sessions; signed token in a protected cookie; external identity provider.

## Comparison

| Option | For | Against |
|---|---|---|
| Token in browser storage | Simple | Any injected script can read it |
| Server-stored sessions | Can be revoked at once | Another table and lookup |
| **Signed cookie** | Scripts cannot read it | A copied token works until it expires |
| Identity provider | Single sign-on, MFA | A reviewer cannot easily run it |

## Selected approach

Argon2 password hashes. A 60-minute signed token in an HttpOnly, SameSite=Strict cookie. The token holds only the user ID; the role is read from the database for each request. The browser reaches the API through the Nuxt server on the same origin.

## Technical justification

Reading the role each time makes a role change take effect immediately. The same origin removes the need for CORS rules and lets the cookie be Strict, which blocks cross-site requests.

## Security and safety

Unknown emails and wrong passwords give the same reply. Five failures block an email for five minutes. Validation errors name fields but never repeat values. The app refuses to start with placeholder secrets.

## Performance and scalability

One extra database lookup per request. The login limit is held in memory, so it suits one process.

## Consequences and trade-offs

Logging out clears the cookie but does not cancel a copied token. Someone could deliberately lock an account for five minutes.

## Verification

Tests cover expired, forged and unsigned tokens, role changes, and every document route for signed-out and public users. Revisit with single sign-on (D04).
