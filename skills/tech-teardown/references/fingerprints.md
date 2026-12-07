# Fingerprints

Lookup tables for reading `passive_signals.sh` output. Each entry maps a raw signal to a vendor or technology and the layer it belongs to. TXT tokens, headers and host groups name their layer below. SPF senders, MX hosts and the DMARC report vendor go in email, support and business tools; NS hosts, CNAME targets and IP owners go in hosting and CDN; a cookie name goes in the layer of the technology it names. Token keys marked † were seen in live DNS on 24-25 Oct 2026, on linear.app, vercel.com and ten large SaaS domains. For a signal that is not listed, search it once (rule 7 in `grading.md`); if it is still unknown, list it in Gaps as unidentified.

## DNS TXT verification tokens

The key names the vendor; the value is noise and stays out of the teardown. A token proves an account with the vendor, not what the company uses it for.

| Token key (prefix) | Vendor | Layer |
|---|---|---|
| `google-site-verification=` † | Google Search Console or Workspace | email, support and business tools |
| `MS=ms` † | Microsoft 365 or Entra ID tenant | email, support and business tools |
| `DirectFedAuthUrl=` † | Microsoft Entra ID direct federation (staff sign-in to the company's own tenant) | email, support and business tools |
| `atlassian-domain-verification=` †, `atlassian-sending-domain-verification=` † | Atlassian (Jira, Confluence) | developer tooling |
| `status-page-domain-verification=` † | Atlassian Statuspage | analytics and monitoring |
| `docusign=` † | DocuSign | email, support and business tools |
| `stripe-verification=` † | Stripe | payments |
| `apple-domain-verification=` † | Apple business services | email, support and business tools |
| `facebook-domain-verification=` † | Meta Business | email, support and business tools |
| `adobe-idp-site-verification=` † | Adobe Admin Console | email, support and business tools |
| `openai-domain-verification=` † | OpenAI (ChatGPT business plans or API organisation) | AI and ML |
| `anthropic-domain-verification-<id>=` † | Anthropic (Claude organisation) | AI and ML |
| `perplexity-ai-domain-verification-<id>=` † | Perplexity | AI and ML |
| `elevenlabs` † | ElevenLabs | AI and ML |
| `cursor-domain-verification-<id>=` † | Cursor (team) | developer tooling |
| `amp-by-sourcegraph-domain-verification-<id>=` † | Amp, Sourcegraph's coding agent | developer tooling |
| `linear-domain-verification=` † | Linear | developer tooling |
| `docker-verification=` † | Docker Hub organisation | developer tooling |
| `postman-domain-verification=` † | Postman | developer tooling |
| `jetbrains-domain-verification=` † | JetBrains | developer tooling |
| `_visual-studio-marketplace-<publisher>` † | VS Code Marketplace publisher | developer tooling |
| `launchdarkly-domain-verification=` † | LaunchDarkly | analytics and monitoring |
| `mixpanel-domain-verify=` † | Mixpanel | analytics and monitoring |
| `segment-site-verification=` † | Segment | analytics and monitoring |
| `pendo-domain-verification=` † | Pendo | analytics and monitoring |
| `mongodb-site-verification=` † | MongoDB Atlas | data stores |
| `planet-scale-domain-verification-<id>=` † | PlanetScale | data stores |
| `heroku-domain-verification=` † | Heroku | hosting and CDN |
| `vercel-domain-verification=` † | Vercel | hosting and CDN |
| `cloudflare_dashboard_sso` † | Cloudflare dashboard SSO | hosting and CDN |
| `globalsign-domain-verification=`, `_globalsign-domain-verification=` † | GlobalSign certificates | hosting and CDN |
| `stytch_verification_dns` † | Stytch | auth |
| `1password-site-verification=` †, `lastpass-verification-code=` † | 1Password, LastPass (staff password managers) | email, support and business tools |
| `h1-domain-verification=` †, `bugcrowd-verification=` † | HackerOne, Bugcrowd (bug bounty) | developer tooling |
| `detectify-verification=` †, `censys-domain-verification=` †, `wiz-domain-verification=` † | Detectify, Censys, Wiz (security scanning) | hosting and CDN |
| `onetrust-domain-verification=` † | OneTrust (consent, privacy) | email, support and business tools |
| `slack-domain-verification=` † | Slack | email, support and business tools |
| `notion-domain-verification=` †, `notion_verify_` † | Notion | email, support and business tools |
| `ZOOM_verify_` †, `zoom-domain-verification=` † | Zoom | email, support and business tools |
| `cisco-ci-domain-verification=` † | Cisco Webex | email, support and business tools |
| `box-domain-verification=` †, `dropbox-domain-verification=` † | Box, Dropbox | email, support and business tools |
| `figma-domain-verification=` †, `miro-verification=` †, `whimsical=` †, `canva-site-verification=` † | Figma, Miro, Whimsical, Canva | email, support and business tools |
| `airtable-verification=` †, `smartsheet-site-validation=` † | Airtable, Smartsheet | email, support and business tools |
| `zapier-domain-verification-challenge=` † | Zapier | email, support and business tools |
| `loom-verification=` †, `loom-site-verification=` † | Loom | email, support and business tools |
| `hubspot-developer-verification=` †, `hubspot-domain-verification=` † | HubSpot | email, support and business tools |
| `klaviyo-site-verification=` † | Klaviyo (marketing email) | email, support and business tools |
| `SFMC-` † | Salesforce Marketing Cloud | email, support and business tools |
| `pardot<number>` † | Salesforce Account Engagement (Pardot) | email, support and business tools |
| `00D` + 12 characters † | Salesforce organisation ID | email, support and business tools |
| `drift-domain-verification=` † | Drift (chat) | email, support and business tools |
| `twilio-domain-verification=` † | Twilio | email, support and business tools |
| `calendly-site-verification=` † | Calendly | email, support and business tools |
| `rippling-domain-verification=` † | Rippling (HR and IT) | email, support and business tools |
| `jamf-site-verification=` † | Jamf (Apple device management) | email, support and business tools |
| `knowbe4-site-verification=` † | KnowBe4 (security training) | email, support and business tools |
| `carta-domain-verification-<id>=` † | Carta (equity) | email, support and business tools |
| `ahrefs-site-verification_` † | Ahrefs (SEO) | email, support and business tools |
| `v=MCPv1; k=ed25519; p=` †, `v=MCPv1; k=ecdsap384; p=` | Official MCP Registry namespace proof: the company can publish MCP servers under its domain name ([MCP Registry docs](https://modelcontextprotocol.io/registry/authentication)) | AI and ML |

Bare random strings (`_qcd9...`, `C575019D1B`) and a generic `domain-verification=` are unidentified until a search ties them to a vendor. Keys seen on vercel.com on 25 Oct 2026 that no source has yet tied to a vendor: `plain-domain-verification-<id>=`, `serval-domain-verification-<id>=`, `remote-domain-verification=`, `gather-domain-verification=`, `doordash-verification=` and `_saml-domain-challenge=`. The first word of such a key probably names the vendor, but look each up once before you name it.

## SPF senders (`include:` in the SPF record)

| Include | Sender | Include | Sender |
|---|---|---|---|
| `_spf.google.com`, `_netblocks*.google.com` | Google Workspace | `spf.protection.outlook.com` | Microsoft 365 |
| `amazonses.com` | Amazon SES | `sendgrid.net` | SendGrid (Twilio) |
| `mailgun.org` | Mailgun | `spf.mtasv.net` | Postmark |
| `<id>.spf<nn>.hubspotemail.net` | HubSpot | `mktomail.com` | Marketo (Adobe) |
| `_spf.salesforce.com` | Salesforce | `cust-spf.exacttarget.com` | Salesforce Marketing Cloud |
| `servers.mcsv.net`, `spf1.mcsv.net` | Mailchimp | `spf.mandrillapp.com` | Mailchimp Transactional |
| `mail.zendesk.com` | Zendesk | `stspg-customer.com` | Atlassian Statuspage |
| `spf1.atlassian.com`, `spf3.atlassian.com` | Atlassian | `mg-spf.greenhouse.io` | Greenhouse (recruiting email) |
| `_spf.qualtrics.com` | Qualtrics | `*.pphosted.com` | Proofpoint |
| `sparkpostmail.com` | SparkPost | `zoho.com`, `zoho.eu` | Zoho Mail |

## MX hosts

| MX host | Mail provider |
|---|---|
| `aspmx.l.google.com`, `*.googlemail.com`, `smtp.google.com` | Google Workspace |
| `*.mail.protection.outlook.com` | Microsoft 365 |
| `*.pphosted.com` | Proofpoint (filtering in front of the real provider) |
| `*.mimecast.com` | Mimecast |
| `*.iphmx.com` | Cisco Secure Email |
| `mx*.zoho.com`, `mx*.zoho.eu` | Zoho Mail |
| `*.messagingengine.com` | Fastmail |
| `inbound-smtp.*.amazonaws.com` | Amazon SES inbound |
| `mxa.mailgun.org`, `mxb.mailgun.org` | Mailgun inbound |

The DMARC `rua=` domain names the email-security vendor that reads the reports, for example `dmarcdigests.com` (DMARC Digests, on linear.app) and `dmarcanalyzer.com` (Mimecast DMARC Analyzer, on vercel.com).

## NS hosts and CNAME targets

| Name server | DNS host | CNAME target | Host |
|---|---|---|---|
| `*.ns.cloudflare.com` | Cloudflare | `cname.vercel-dns.com` | Vercel |
| `ns-*.awsdns-*` | Amazon Route 53 | `*.cloudfront.net` | Amazon CloudFront |
| `ns*.vercel-dns.com` | Vercel | `*.elb.amazonaws.com` | AWS load balancer |
| `ns-cloud-*.googledomains.com` | Google Cloud DNS | `*.awsglobalaccelerator.com` | AWS Global Accelerator |
| `*.azure-dns.*` | Azure DNS | `*.fastly.net`, `*.fastlylb.net` | Fastly |
| `*.nsone.net` | NS1 (IBM) | `*.edgekey.net`, `*.akamaiedge.net` | Akamai |
| `*.akam.net` | Akamai Edge DNS | `*.azurefd.net`, `*.azureedge.net` | Azure Front Door, Azure CDN |
| `*.ultradns.*` | UltraDNS | `*.netlify.app` | Netlify |
| `*.dnsimple.com` | DNSimple | `*.herokudns.com` | Heroku |
| `*.domaincontrol.com` | GoDaddy | `*.web.app`, `*.firebaseapp.com` | Firebase Hosting |
| `*.registrar-servers.com` | Namecheap | `*.pages.dev`, `*.workers.dev` | Cloudflare Pages or Workers |
| | | `*.github.io` | GitHub Pages |
| | | `proxy-ssl.webflow.com` | Webflow (marketing site) |
| | | `*.hs-sites.com`, `*.hubspot.net` | HubSpot CMS (marketing site) |
| | | `shops.myshopify.com` | Shopify |
| | | `*.fly.dev`, `*.onrender.com`, `*.up.railway.app` | Fly.io, Render, Railway |

The IP owner that the script prints is the network, not always the platform. AWS-owned addresses can be Vercel, Netlify or another platform built on AWS: vercel.com resolves to AS16509 (AMAZON-02) and answers with `server: Vercel`. Read the owner together with the headers.

## Response headers

| Header | Means | Layer |
|---|---|---|
| `server: cloudflare`, `cf-ray`, `cf-cache-status` | Cloudflare proxy and CDN | hosting and CDN |
| `server: Vercel`, `x-vercel-id`, `x-vercel-cache` | Vercel; the `x-vercel-id` prefix is the edge region (`iad1` = Washington DC) | hosting and CDN |
| `x-amz-cf-id`, `x-amz-cf-pop`, `x-cache: ... cloudfront` | Amazon CloudFront | hosting and CDN |
| `x-served-by: cache-...`, `x-fastly-request-id` | Fastly | hosting and CDN |
| `server: AkamaiGHost`, `x-akamai-*` | Akamai | hosting and CDN |
| `server: Netlify`, `x-nf-request-id` | Netlify | hosting and CDN |
| `fly-request-id` | Fly.io | hosting and CDN |
| `x-render-origin-server` | Render | hosting and CDN |
| `via: 1.1 google` | Google Cloud load balancer (seen behind Cloudflare on linear.app and api.linear.app) | hosting and CDN |
| `server: Google Frontend`, `x-cloud-trace-context` | Google App Engine, Cloud Run or Firebase | hosting and CDN |
| `x-azure-ref`, `x-ms-request-id` | Azure Front Door or Azure services | hosting and CDN |
| `x-amzn-requestid`, `x-amz-apigw-id`, `x-amzn-trace-id` | AWS API Gateway or load balancer | hosting and CDN |
| `server: envoy`, `x-envoy-upstream-service-time` | Envoy proxy, often a service mesh | hosting and CDN |
| `x-kong-proxy-latency`, `via: kong/...` | Kong gateway | hosting and CDN |
| `x-github-request-id` | GitHub Pages | hosting and CDN |
| `x-powered-by: Next.js`, `x-nextjs-cache`, `x-nextjs-prerender`, `x-matched-path` | Next.js, unless `x-vinext-*` headers also appear | frontend |
| `x-vinext-cache`, `X-Vinext-*` names in `vary` | vinext, Cloudflare's Vite-based rebuild of the Next.js API; it sends Next.js headers too (seen on linear.app; the header is defined in [cloudflare/vinext](https://github.com/cloudflare/vinext/blob/main/packages/vinext/src/server/headers.ts)) | frontend |
| `x-powered-by: Payload` | Payload CMS (seen on vercel.com) | frontend |
| `x-powered-by: Express` | Express on Node.js | backend and languages |
| `x-powered-by: PHP/...`, `x-powered-by: ASP.NET` | PHP, ASP.NET | backend and languages |
| `x-drupal-cache`, `link: <.../wp-json/>` | Drupal, WordPress | frontend |
| `x-shopify-stage`, `x-wix-request-id` | Shopify, Wix | frontend |
| `report-to`, `nel`, `reporting-endpoints` | the reporting vendor in the URL (for example `*.ingest.sentry.io` = Sentry) | analytics and monitoring |

## Cookie names (values are never printed)

| Cookie | Means |
|---|---|
| `__cf_bm`, `cf_clearance`, `__cflb` | Cloudflare bot management, challenge or load balancing |
| `AWSALB`, `AWSALBCORS`, `AWSELB` | AWS load balancer |
| `JSESSIONID` | Java servlet container |
| `PHPSESSID`; `laravel_session` | PHP; Laravel |
| `csrftoken` with `sessionid` | Django |
| `_<app>_session` | Ruby on Rails |
| `connect.sid` | Express session (Node.js) |
| `ARRAffinity` | Azure App Service |
| `__Secure-next-auth.session-token`, `authjs.session-token` | NextAuth or Auth.js |
| `__client_uat` | Clerk |
| `ajs_anonymous_id` | Segment |

## Hosts in the CSP and the HTML, by layer

- **frontend** (content, fonts and media): `cdn.sanity.io`, `*.api.sanity.io` Sanity CMS; `images.ctfassets.net`, `*.contentful.com` Contentful; `*.storyblok.com` Storyblok; `*.prismic.io` Prismic; `assets.website-files.com` Webflow; `framerusercontent.com` Framer; `use.typekit.net` Adobe Fonts; `fonts.googleapis.com`, `fonts.gstatic.com` Google Fonts; `*.cloudinary.com` Cloudinary; `*.imgix.net` imgix; `*.mux.com` Mux video; `fast.wistia.net` Wistia.
- **data stores** (object storage, search, and data services the browser calls): `storage.googleapis.com` Google Cloud Storage; `*.s3.amazonaws.com`, `s3.amazonaws.com` Amazon S3; `*.blob.core.windows.net` Azure Blob; `*.r2.dev`, `*.r2.cloudflarestorage.com` Cloudflare R2; `*.public.blob.vercel-storage.com` Vercel Blob; `*.algolia.net`, `*.algolianet.com` Algolia search; `*.pusher.com` Pusher; `realtime.ably.io` Ably; `*.supabase.co` Supabase; `*.firebaseio.com` Firebase; `*.convex.cloud` Convex; `*.liveblocks.io` Liveblocks.
- **auth**: `*.auth0.com` Auth0; `clerk.<domain>`, `*.clerk.accounts.dev` Clerk; `api.workos.com` WorkOS; `*.okta.com` Okta; `*.stytch.com` Stytch; `challenges.cloudflare.com` Cloudflare Turnstile (bot check); `www.google.com/recaptcha`, `www.recaptcha.net` reCAPTCHA; `*.hcaptcha.com` hCaptcha.
- **payments**: `js.stripe.com`, `checkout.stripe.com`, `m.stripe.network` Stripe; `cdn.paddle.com` Paddle; `*.chargebee.com` Chargebee; `*.recurly.com` Recurly; `*.paypal.com` PayPal; `*.braintreegateway.com` Braintree.
- **analytics and monitoring**: `*.ingest.sentry.io` Sentry; `browser-intake-*.datadoghq.com` Datadog RUM; `js-agent.newrelic.com`, `bam.nr-data.net` New Relic; `*.lr-ingest.io` LogRocket; `*.fullstory.com` FullStory; `*.hotjar.com` Hotjar; `*.posthog.com` PostHog; `cdn.segment.com`, `api.segment.io` Segment; `*.amplitude.com` Amplitude; `*.mixpanel.com` Mixpanel; `*.heapanalytics.com` Heap; `www.googletagmanager.com` Google Tag Manager; `*.google-analytics.com` Google Analytics; `va.vercel-scripts.com`, `cdn.vercel-insights.com` Vercel Analytics; `static.cloudflareinsights.com` Cloudflare Web Analytics; `plausible.io` Plausible; `*.launchdarkly.com` LaunchDarkly; `featuregates.org`, `*.statsig.com` Statsig; `*.chmln-cdn.com` Chameleon; `*.pendo.io` Pendo.
- **analytics and monitoring** (marketing and ads): `snap.licdn.com`, `*.ads.linkedin.com` LinkedIn Insight Tag; `connect.facebook.net` Meta Pixel; `*.doubleclick.net` Google Ads; `static.ads-twitter.com` X Ads; `www.redditstatic.com` Reddit Pixel; `bat.bing.com` Microsoft Ads; `risk.clearbit.com` Clearbit; `js.hs-scripts.com`, `*.hs-analytics.net` HubSpot; `munchkin.marketo.net` Marketo.
- **analytics and monitoring** (status pages): `statuspage.incident.io` incident.io status page; `*.statuspage.io` Atlassian Statuspage.
- **email, support and business tools** (support, consent and trust): `widget.intercom.io`, `*.intercomcdn.com` Intercom; `static.zdassets.com` Zendesk; `*.crisp.chat` Crisp; `*.calendly.com` Calendly; `*.chilipiper.com` Chili Piper; `cdn.cookielaw.org` OneTrust consent; `consent.cookiebot.com` Cookiebot; `*.vanta.com` Vanta trust centre.
- **AI and ML**: `api.openai.com` and its `us.`/`eu.` variants OpenAI API; `*.anthropic.com` Anthropic; `*.elevenlabs.io` ElevenLabs.

## Status-page and trust-centre vendors

The script's `hints:` come from page HTML and headers, never from the CSP header. Status pages: Atlassian Statuspage and incident.io serve `/api/v2/components.json` and `/api/v2/incidents.json`; Instatus, Better Stack, status.io and Sorry have their own formats, so read the page. Trust centres: Vanta, SafeBase, Drata, Conveyor, Whistic, Secureframe, TrustCloud, Sprinto, OneTrust, TrustArc and Hyperproof. Most render in JavaScript (see Sub-processor list in `sources.md`).
