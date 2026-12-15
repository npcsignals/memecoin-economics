# Arena source inspection

- URL checked: https://www.bitquery.io/investigations/who-got-rich-on-pumpfun
- HTML SHA-256: bce7b9fcb15feaea6b669d831671aa65331bbad71dd30617854c7557787f9f73
- Open Graph publication and modification timestamps: 2026-10-22T18:00:00.000Z.
- The relevant public labels are “A $4,223 trade that turned into $4.92 million,” the 57-minute running totals and the “How a wash loop works” diagram. The chart axes provide relative time. Inspection covered inline HTML, embedded page data, chart labels, anchors and address-/signature-length base58 strings.
- Ten unique address-sized strings with digits were recovered in the live copy. Every one is displayed as an address for a different named token example. None was anchored to Arena. No signature-length string identified an Arena trade. This is an audit of the accessible page and not of Bitquery’s underlying database.
- The accepted match would require both the pool and at least one trade or funding transfer to anchor the chronology, with remaining events checked against finalized receipts. Candidate index responses are in this directory. Additional same-name candidates could exist.
