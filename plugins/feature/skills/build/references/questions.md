# Often Forgotten

What to settle for common kinds of features. Look for the answer in the code first. Ask the user only
what changes the design, and assume the rest.

Contents: [caching](#caching), [rate limiting](#rate-limiting), [login and
permissions](#login-and-permissions), [API endpoints](#api-endpoints), [database
changes](#database-changes), [background jobs](#background-jobs), [file uploads](#file-uploads),
[outside services](#outside-services), [notifications](#notifications), [search and
lists](#search-and-lists), [payments](#payments), [user interface](#user-interface).

## Caching

- What is slow, and was it measured? A missing index or repeated queries may be the real cause.
- How old may the data be? What must be correct at once, such as prices or permissions?
- What makes an entry invalid, and does every place that writes the data do that?
- Does the key contain everything that the result depends on, such as the user, tenant, language, and
  permissions? Otherwise one user sees the data of another.
- Is there one server or several? In memory, each has its own copy, and it is empty after a restart.
- What limits its size? What happens when the cache is down, or many requests miss at once?

## Rate Limiting

- Is it against abuse, for fairness, or to control cost? This decides the limits.
- Who is counted: user, API key, or IP address? Behind a proxy, which header can be trusted?
- Is there one server or several? Several need shared counters that are changed atomically.
- Which requests are free, such as health checks or internal calls? Does login need a stricter limit?
- What does the client get? Usually status 429 with `Retry-After`.
- If the counter storage is down, do requests pass or fail?

## Login and Permissions

- Does the project have a library or service for this? Don't write password or token handling by hand.
- Who may do what, and is it checked on the server for every path to the data?
- How long do sessions last, and how are they ended, also after a password change?
- Do error messages reveal which accounts exist? Is there a limit on attempts?
- What happens to existing users?

## API Endpoints

- Who calls it, and what must stay compatible?
- Which format do other endpoints use for errors, pages, dates, and names?
- Who may call it, and may they see this particular record?
- Is it safe to send the same request twice?

## Database Changes

- How much data is there? Does the migration lock a table that is in use?
- Does the old version of the code work with the new schema while it is being deployed?
- What do existing rows get? Can the change be undone?
- Which queries need an index?

## Background Jobs

- Does the project have a queue or scheduler already?
- Is it safe to run a job twice? Most queues do that sometimes.
- How often is it tried again, and who notices when it fails for good?
- What happens to running jobs during a deployment?

## File Uploads

- Which types and sizes are allowed, and is that checked on the server, by content and not only name?
- Where are files kept, who may read them, and when are they deleted?
- Are file names made safe, so that they can't point to another folder?

## Outside Services

- What happens when it is slow or down: a timeout, another try, or an alternative?
- Where do the keys come from, and is there a test mode?
- What does it cost, what are its limits, and which personal data is sent to it?

## Notifications

- Who gets them, how can they be turned off, and in which language are they?
- What prevents sending one twice, or to real people from a test system?
- Are many events combined into one message?

## Search and Lists

- How many entries are there now, and how many are expected? Are pages needed?
- What is the order, and is it stable between pages?
- Does the search respect permissions?

## Payments

- Use the provider's library and hosted forms. Card numbers never pass through this code.
- Are amounts kept in the smallest unit, as whole numbers, with the currency?
- Are webhooks verified, and is it safe to receive one twice or late?
- What about refunds, failed payments, and taxes?

## User Interface

- What is shown while loading, when empty, after an error, and with very long content?
- Which existing components and styles fit?
- Does it work with a keyboard, a screen reader, and on a small screen?
- Do texts need translations?
