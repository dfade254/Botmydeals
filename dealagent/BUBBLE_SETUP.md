# Wiring the DispoHype voice deal agent into Bubble

**This brief is for Bubble's AI agent, or whoever builds in the DispoHype Bubble editor.** Follow the steps in order, and do steps 1–7 in the **development version** first.

## What you're building

Dispensary staff open a **Post a deal** page, tap a mic and say their deal or event, for example "20% off all Stiiizy pods this weekend, limit two." An outside service (the *deal agent*) writes up the post, reads it back, and when they say "yes" it calls a Bubble backend workflow that creates the post. Bubble does three things:

1. It **asks the agent for a panel link** for the signed-in staff member's store (API Connector, server side).
2. It **shows the panel** in an HTML element on a page.
3. It **receives finished posts** through a backend workflow and saves them.

```
Staff phone ──► Bubble page "post-deal" ──(API Connector: Start session)──► Deal agent
                     │ HTML element: <iframe src=panel link>  ◄──────────────── panel link
                     ▼
               Staff talks to the panel ──► Deal agent ──(Workflow API: dealagent_create_post)──► Bubble DB
```

You need two values from whoever runs the agent service:

- `AGENT_URL`: the service's public https address, e.g. `https://dealagent.example.com`
- `DEALAGENT_API_KEY`: a secret. Put it only in a **Private** API Connector header, never on a page.

---

## Step 1: Data

**Store** (use the existing data type that represents a dispensary). Add:

| Field | Type | Notes |
|---|---|---|
| `timezone` | text | An IANA name such as `America/Denver`. If it's empty, the agent uses Pacific time. |

**User**: each staff user must link to their Store (e.g. `User.store` of type Store). If that field already exists, use it.

**Option set** `PostStatus`, with options **Live**, **Needs review**, **Rejected**.

**Posts.** If the app already has **Deal** and **Event** data types, add the fields below to both and keep using them. If not, create one data type **Post** with all of these fields:

| Field | Type |
|---|---|
| `store` | Store |
| `kind` | text (`deal` or `event`; leave this out if Deal and Event are separate types) |
| `title` | text |
| `description` | text |
| `brand` | text |
| `categories` | text, **a list** (any of: Flower, Concentrates, Pre-rolls, In-store deal, Online deal, Raffles, Gift card) |
| `discount` | text |
| `starts_at` | date |
| `ends_at` | date |
| `repeat_days` | text, e.g. `Fri,Sat` (empty means every day between the dates) |
| `start_time` | text, `HH:MM` 24-hour or empty |
| `end_time` | text |
| `fine_print` | text |
| `image` | image (the feature photo; may be empty) |
| `status` | PostStatus |
| `review_notes` | text |
| `source` | text |
| `transcript` | text (what staff said; for admins only) |
| `agent_key` | text (prevents duplicates) |

**Privacy rules:** everyone can read posts whose `status` is **Live**. Only admins can read `transcript` and `review_notes`.

## Step 2: Turn on the Workflow API

1. Go to **Settings → API** and tick **This app exposes a Workflow API**.
2. Under **API Tokens**, click **Generate a new API token** and name it `dealagent`.
3. Send that token privately to whoever runs the agent. They set it as `BUBBLE_API_TOKEN`. Don't paste it into any page or workflow.

## Step 3: The backend workflow that receives posts

Go to **Backend workflows**, click **New API workflow**, and name it exactly **`dealagent_create_post`**.

- **Expose as a public API workflow:** yes
- **This workflow can be run without authentication:** **no**. The agent sends the API token.
- **Ignore privacy rules when running the workflow:** yes
- **Parameter definition:** Manual definition. Add these parameters. All are optional except `store`, `kind`, `title`, `starts_at`, `ends_at` and `agent_key`, and none is a list.

| Key | Type |
|---|---|
| `store` | Store (the agent sends the Store's unique id) |
| `kind` | text |
| `title` | text |
| `description` | text |
| `brand` | text |
| `categories` | text (comma-separated, e.g. `Pre-rolls,In-store deal`) |
| `discount` | text |
| `starts_at` | date |
| `ends_at` | date |
| `repeat_days` | text |
| `start_time` | text |
| `end_time` | text |
| `fine_print` | text |
| `image` | image (sent only when they added a photo) |
| `needs_review` | yes / no |
| `review_notes` | text |
| `transcript` | text |
| `agent_key` | text |

The feature photo arrives the way Bubble's Workflow API takes files, `{"filename": "deal-….jpg", "contents": "<base64>", "private": false}`, already shrunk to about 1280 px wide. Bubble stores it and the `image` field holds the uploaded file.

The dates arrive as ISO 8601 timestamps with the store's time zone offset (e.g. `2026-12-20T14:00:00-07:00`). Bubble reads them as dates without any conversion.

**Actions:**

1. **Create a new Post.** Set *Only when* to `Do a search for Posts (agent_key = agent_key):count is 0`. Set every field from the parameter with the same name, except `categories`: set it to `categories:split by (,)`. Also set:
   - `status` = `needs_review is yes` → **Needs review**, otherwise **Live** (use `:formatted as` / conditional, or two create actions with opposite *Only when* conditions).
   - `source` = `voice agent`
   *(If Deal and Event are separate types, use two create actions: one for Deal with `Only when kind is "deal"`, and one for Event with `Only when kind is "event"`.)*
2. **Return data from API** with key `post_id` and value `Result of step 1's unique id`.

## Step 4: API Connector, the call that opens a panel

Install the **API Connector** plugin if it isn't installed, then click **Add another API**.

- **API name:** `DispoHype Deal Agent`
- **Authentication:** None or self-handled
- **Shared header:** key `Authorization`, value `Bearer DEALAGENT_API_KEY` (the real key). Tick **Private**.

Add a call:

- **Name:** `Start session`
- **Use as:** **Action**. Actions run on Bubble's server, which keeps the key out of the browser.
- **Data type:** JSON
- **Method / URL:** `POST` `AGENT_URL/api/session`
- **Body type:** JSON. Body:

```json
{"store_id": "<store_id>", "store_name": "<store_name>", "timezone": "<timezone>", "user_id": "<user_id>"}
```

Leave all four `<…>` parameters **not** private, because the page fills them in. To initialize the call, use a real Store's unique id and name. The response contains `url` (text) and `expires_at` (number).

## Step 5: The "Post a deal" page

1. Create a page named **`post-deal`**. Make it responsive, about 420 px wide on phones and centered up to 640 px on desktop, with background `#080808` so it blends with the panel.
2. Only signed-in staff can use it. In **Page is loaded**: if `Current User is logged out` or `Current User's store is empty`, go to the login page.
3. Add a custom state on the page: **`agent_url`**, type text.
4. In the workflow **Page is loaded**, only when `Current User's store is not empty`:
   1. Plugins → **DispoHype Deal Agent – Start session**, with
      - `store_id` = `Current User's store's unique id`
      - `store_name` = `Current User's store's name`
      - `timezone` = `Current User's store's timezone` (fallback `America/Los_Angeles` when empty)
      - `user_id` = `Current User's unique id`
   2. **Set state** `agent_url` on the page to `Result of step 1's url`.
5. Add an **HTML element** that fills the page (width 100%, min height 760 px; on mobile fit the height to the screen). Make it visible only when `agent_url is not empty`, and leave *Display as iframe* unticked. Content (insert `agent_url` as dynamic data where shown):

```html
<iframe src="[page's agent_url]" allow="microphone; autoplay"
        style="width:100%;height:100%;min-height:760px;border:0;display:block;background:#080808"></iframe>
```

The `allow="microphone"` part is required, or the mic won't work. A link lasts 12 hours, and reloading the page gets a fresh one.

6. Add a **Post a deal** button to the store dashboard and the store owner menu that goes to `post-deal`. Tell stores they can open `dispohype.com/post-deal` on their phone and choose **Add to Home Screen**. That gives them a one-tap mic.

New posts appear on their own in any list that searches Posts, because Bubble searches update live.

## Step 6: Showing posts and reviewing flagged ones

- **On store pages and in deal feeds:** search Posts where `status = Live`, `ends_at > Current date/time` and `starts_at < Current date/time +(days) 1`. Then, if `repeat_days` is not empty, keep only posts whose `repeat_days` contains today's short weekday: `Current date/time:formatted as ddd`, which gives `Mon`, `Tue` and so on. Check this in your app's date format settings, because the agent sends exactly `Mon,Tue,Wed,Thu,Fri,Sat,Sun`.
- **Feature image and categories:** in the deal card, show `image` when it is not empty (otherwise the store's logo). To filter the feed by category, add `categories contains [the chosen category]` to the search.
- **Admin page `post-review`** (admins only): a list of Posts with `status = Needs review`. Show title, store, `review_notes` and `transcript`, with **Approve** (status → Live), **Edit** and **Reject** (status → Rejected) buttons. The agent flags health claims, content that appeals to minors, free cannabis giveaways, overconsumption language, and on-site consumption or driving.
- **Optional:** send an email to the store when its post is approved or rejected.

## Step 7: Reminders (this is what keeps stores posting)

These need backend workflows, which require a paid Bubble plan.

1. Backend workflow **`nudge_store`** with parameter `store` (Store): **Send email** to the store's contact email:
   - Subject: "Got a deal for this weekend?"
   - Body: "Tap the mic and say it, and DispoHype posts it in seconds: https://dispohype.com/post-deal"
   - Skip the email when the store already has a Live post that ends after this Sunday.
2. Backend workflow **`weekly_nudge`**: **Schedule API workflow on a list**, with list = `Search for Stores (active = yes)`, workflow = `nudge_store`, and scheduled date = Current date/time. At the end, schedule `weekly_nudge` itself for the same time next week so it repeats. Start it once by hand on a **Thursday at 10:00** in the stores' main time zone.
3. **Optional, daily:** email stores whose posts end within 2 days: "Your deals end soon: renew them by voice in 10 seconds." Include the same link.
4. **Optional:** send a nudge 3 days before 4/20, 7/10, Black Friday and Green Wednesday.

## Step 8: Test, then go live

1. Ask the person running the agent to set `BUBBLE_WF_BASE` to `https://dispohype.com/version-test/api/1.1/wf`.
2. In the development version, sign in as a staff test user and open `post-deal`. Say "Ten percent off all edibles today", then "Yes, post it." A Post appears with status Live.
3. Say "Gummies that help with anxiety, 15 percent off." The draft shows a heads-up, and after posting, its status is **Needs review**.
4. Tap **Post** twice quickly. Only one Post is created, because `agent_key` blocks duplicates.
5. Deploy to Live, and have the agent switch `BUBBLE_WF_BASE` to `https://dispohype.com/api/1.1/wf`.

**If something goes wrong:**

| Symptom | Fix |
|---|---|
| The panel is blank | The `iframe` `src` must be the dynamic `agent_url`. The page's domain must also be in the agent's `DEALAGENT_EMBED_ORIGINS`. |
| "This panel has expired" | Reload the page (links last 12 h). |
| "This window can't use the mic" | The iframe is missing `allow="microphone"` (Step 5). Add it exactly as shown. Until then, the panel offers an **Open with mic** button that opens it in its own tab, where the browser asks. |
| "Microphone is turned off for this site" | The person tapped "Don't allow" earlier, so the browser won't ask again. Tap the lock or “aA” icon by the address, set Microphone to Allow, and reload. |
| Drafts work but posting fails | The workflow name is wrong, *run without authentication* is ticked, the token is wrong, or `BUBBLE_WF_BASE` points at the wrong version. The agent's server log shows Bubble's error. |
| Dates are off by hours | The Store's `timezone` is missing or wrong. |

## Brands: featured products

The same agent has a second version for brands. Brand reps tap the mic and describe a product, and the agent asks for its type, a description and where to buy it (they pick New Mexico dispensaries from the state's licensed list, or say them). They can add a product photo, and the product is featured when they say "feature it". It uses the same server, API key and API Connector. Only these pieces are new.

**Data.** If the app has no **Brand** type yet, create one with at least a `name` (text). Staff users of a brand link to it with `User.brand` (Brand). Create a data type **FeaturedProduct**:

| Field | Type |
|---|---|
| `brand` | Brand |
| `name` | text |
| `product_type` | text (one of: Flower, Pre-rolls, Vapes, Concentrates, Edibles, Beverages, Tinctures, Topicals, Accessories; may be empty) |
| `strain` | text (Indica, Sativa, Hybrid, CBD or empty) |
| `size` | text, e.g. `1g` |
| `thc` | text, e.g. `85% THC` |
| `price` | text, e.g. `$35` |
| `description` | text |
| `where_to_buy` | text, **a list** (each item `Dispensary name — City`, or just `All our retailers`) |
| `image` | image |
| `status` | PostStatus |
| `review_notes` | text |
| `transcript` | text (admins only) |
| `agent_key` | text (prevents duplicates) |

**Backend workflow `dealagent_create_product`.** Set it up like `dealagent_create_post` (public API workflow, needs authentication, ignores privacy rules). Its parameters are the fields above, with these differences: `brand` is a Brand (the agent sends the Brand's unique id), `where_to_buy` is text **marked "is a list"**, `needs_review` is yes / no in place of `status`, and `image` is an image that is sent only when they added a photo. Required parameters: `brand`, `name` and `agent_key`. Featured products have no end date: they stay up until the brand or an admin takes them down (add a **Remove** button on the brand dashboard that sets `status` to Rejected or deletes the thing). Actions:

1. **Create a new FeaturedProduct**, only when `Do a search for FeaturedProducts (agent_key = agent_key):count is 0`. Set each field from its parameter, and set `status` to **Needs review** when `needs_review is yes`, otherwise **Live**.
2. **Return data from API** with key `post_id` and value `Result of step 1's unique id`.

**API Connector.** In the existing **DispoHype Deal Agent** API, add a second call:

- **Name:** `Start brand session`, used as an **Action**, `POST` `AGENT_URL/api/session`.
- **Body:**

```json
{"account_type": "brand", "brand_id": "<brand_id>", "brand_name": "<brand_name>", "timezone": "<timezone>", "user_id": "<user_id>"}
```

Initialize it with a real Brand's unique id. The response is the same `url` and `expires_at`.

**Page `feature-product`.** Build it like `post-deal` (Step 5), with three changes: only users whose `brand` is not empty can use it; it calls **Start brand session** with `brand_id` = `Current User's brand's unique id` and `brand_name` = `Current User's brand's name`; and the button in the brand dashboard reads **Feature a product**. The iframe needs the same `allow="microphone; autoplay"`.

**Showing them.** Search FeaturedProducts where `status = Live`, newest first. Show the `image`, `name`, brand, `size`, `thc`, `price` and `where_to_buy`. On a dispensary's page, show the ones whose `where_to_buy` contains that dispensary's `Name — City`, or contains `All our retailers`.

**The dispensary list.** The picker uses `dealagent/data/nm_dispensaries.json` on the agent's server: a list of `{"name", "city", "address"}` for New Mexico's licensed retailers. Replace that file to update it. Later it can come from DispoHype's own Store records instead, so a pick links straight to the store's page. Add the Needs review ones to the admin `post-review` page next to posts.

**Server setting.** The agent calls `dealagent_create_product` by default. Set `BUBBLE_WF_PRODUCT` on the server only if you name the workflow differently.

## Shoppers: find deals by voice

The same panel has a third version for shoppers. Someone taps the mic and says what they want ("flower deals in Albuquerque", "pre-rolls near me", "what's on at Sample Shop this weekend"). Claude turns that into search filters, and the matching live deals appear as coupons. The filters show as chips the shopper can tap off, and tapping a chip searches again without calling Claude.

**1. Give each Post its store's name and place.** The search reads posts through Bubble's Data API, which can't follow a link to the Store. So copy these onto every Post when it's created. In `dealagent_create_post`, step 1 (Create a new Post), set them from the `store` parameter:

| Field on Post | Type | Set it to |
|---|---|---|
| `store_name` | text | `store's name` |
| `city` | text | `store's city` |
| `lat` | number | `store's address:lat` (needs a geographic address field on Store) |
| `lng` | number | `store's address:lng` |

Without `lat` and `lng`, "near me" still works, but those deals come last because they have no distance. Fill the four fields on posts that already exist with a one-time **bulk workflow** (Data tab, select all Posts, run a workflow that copies them from the store).

**2. Turn on the Data API for Post.** Go to Settings, then API, tick **Enable Data API**, and tick **Post**. The agent reads with the same `BUBBLE_API_TOKEN`. The privacy rule from Step 1 (everyone can read Live posts) is enough. Keep `transcript` and `review_notes` hidden. The agent asks only for posts whose `ends_at` is in the future, shows only Live ones, and keeps them for a minute, so a busy page costs Bubble one read a minute.

**3. API Connector.** In the **DispoHype Deal Agent** API, add a third call:

- **Name:** `Start shopper session`, used as an **Action**, `POST` `AGENT_URL/api/session`.
- **Body:**

```json
{"account_type": "shopper", "timezone": "America/Denver"}
```

It needs no store or user, so anyone can use it, logged in or not. The response is the same `url` and `expires_at`.

**4. Page `find-deals`** (or a section on the home page):

1. Add an **HTML element** with the iframe below.
2. **When Page is loaded**, run **Start shopper session** and save the `url` to a custom state.
3. Set the iframe's `src` to that state.

```html
<iframe src="[url]" allow="microphone; autoplay; geolocation" style="width:100%;height:100vh;border:0"></iframe>
```

`geolocation` is what lets "near me" ask the shopper for their location. If they say no, the panel tells them to pick a city instead.

**5. The deal page.** Each coupon's **Get this deal →** button opens `https://dispohype.com/deal/<the Post's unique id>`. Make a `deal` page whose type is Post, or set `DEAL_URL` on the server to your own pattern (with `{id}` where the id goes).

**Server settings (only if yours differ):**

- `BUBBLE_DATA_BASE`: the Data API address. By default it's `BUBBLE_WF_BASE` with `/wf` changed to `/obj`.
- `BUBBLE_DEAL_TYPE`: the data type's name in the Data API (`post`).
- `DEAL_URL`
- `SHOPPER_MONTHLY_USD`: the spending cap for all shoppers together each month ($50).
- `SHOPPER_TZ`: `America/Denver`.

Each shopper IP can ask 15 questions a minute and 150 a day. Tapping filter chips doesn't count toward that limit.
