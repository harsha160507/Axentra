# P4: cross-bank join, disclosure budget, merchant passport

**Headline:** we catch 95.6% of rings while sharing 4.7% of customers (share threshold 0.9, 0 honest accounts added to freeze+ by the join) - the same as each bank alone

Operating point: share threshold **0.9** (each bank shares its own accounts with score >= 0.9, plus counterparty tokens on its cross-bank payments, which carry no fields).

## Disclosure curve (passports on)

| threshold | pct_customers_disclosed | ring_detection_rate | false_positives_added |
|---|---|---|---|
| 0.9 | 4.71 | 0.9563 | 0 |
| 0.8 | 5.423 | 0.9563 | 0 |
| 0.7 | 6.048 | 0.9563 | 0 |
| 0.6 | 6.787 | 0.9563 | 0 |
| 0.5 | 7.647 | 0.9563 | 0 |
| 0.4 | 8.74 | 0.9563 | 0 |
| 0.3 | 10.38 | 0.9563 | 2 |
| 0.2 | 13.23 | 0.9563 | 3 |
| 0.1 | 19.5 | 0.9563 | 5 |

## Same sweep with passports off

| threshold | pct_customers_disclosed | ring_detection_rate | false_positives_added |
|---|---|---|---|
| 0.9 | 4.71 | 0.9563 | 0 |
| 0.8 | 5.423 | 0.9563 | 0 |
| 0.7 | 6.048 | 0.9563 | 0 |
| 0.6 | 6.787 | 0.9563 | 0 |
| 0.5 | 7.647 | 0.9563 | 0 |
| 0.4 | 8.74 | 0.9563 | 0 |
| 0.3 | 10.38 | 0.9563 | 2 |
| 0.2 | 13.23 | 0.9563 | 3 |
| 0.1 | 19.5 | 0.9563 | 5 |

## Loose variant: every cross-bank trace counts (no strong-link rule)

Shown to price the rule, not used: it buys a few points of ring detection with many honest customers frozen.

| threshold | pct_customers_disclosed | ring_detection_rate | false_positives_added |
|---|---|---|---|
| 0.9 | 4.71 | 0.9563 | 0 |
| 0.8 | 5.423 | 0.9563 | 0 |
| 0.7 | 6.048 | 0.9563 | 0 |
| 0.6 | 6.787 | 0.9563 | 0 |
| 0.5 | 7.647 | 0.9643 | 290 |
| 0.4 | 8.74 | 0.9722 | 662 |
| 0.3 | 10.38 | 0.9802 | 1230 |
| 0.2 | 13.23 | 0.9802 | 1644 |
| 0.1 | 19.5 | 0.9802 | 2426 |

Ring detection with each bank alone: 95.6% (B8.1: at least one member at freeze+). The own-account model already reaches most rings, so under this metric the strict join adds little; its value is the cross-bank evidence and the whole-ring view, at a disclosure cost shown above.

## Scores alone vs joined (all 40k accounts, operating point)

| band | alone | joined |
|---|---|---|
| clear | 35,846 | 35,846 |
| monitor | 1,439 | 1,439 |
| freeze | 687 | 687 |
| escalate | 2,028 | 2,028 |

- Accounts raised to freeze+ by the join: 0 (0 mules, 0 honest).
- Mule accounts actioned in two-bank rings (94 active rings, 1,061 accounts): alone 966, joined 966.
- Accounts with a cross-bank neighbour at freeze+ (`xbank_ring_neighbours` > 0): 389.
- Customers disclosed with a band: 1,884 of 40,000 (4.71%). Counterparty tokens (no fields) are not counted: almost every account has a cross-bank payment, and those tokens tell the service nothing about the customer.

## Merchant passport

- Issued at 1 May (each bank for its own merchants): 555 of 1,200 merchant accounts.
- Withdrawn by 30 Jun: 41 ({'inflow from flagged accounts >= 5%': 28, 'repeat share below p25': 13}); withdrawn passports are not honoured in the joined score.
- **Measured effect: none on bands.** The passports-on and passports-off curves are identical: the links they down-weight are not the ones that lift any account.
- Effect: links through a passport merchant x 0.4; never drops a link. The model feature `passport_weight` stays 0 (the P2 model was trained with it at 0).

## What crosses the boundary

Per token: band, reason-code names, tokenised link-evidence refs (victim / exit / device keys, HMAC'd with the join key, so merchant refs never show an account id), passport claim. The matching service takes no key; it only returns tokens both banks sent.
