# Methodology

## Public reporting and status

CONFIRMED covers bounded observations or source content verified directly, including the existence of official terms. SUPPORTED marks credible evidence with material limitations. UNRESOLVED marks gaps, and CONTRADICTED means exact evidence rules out a defined claim. The register keeps original classifications and scope by edition; the F-series sets the article's evidence boundary. Transaction rows are deduplicated by chain and signature/hash, preserving variant edition IDs and evidence paths. A register reference may represent a sampled or failed transaction; use the linked receipt for status. Amounts quoted for publication are independently replayed from the sealed public RPC observations in the package.

## Ledger work

All timestamps are UTC. Solana amounts use lamports or token atomic units. USDC uses six decimals. CCTP forward matches use complete message bytes and chain-domain, nonce, receiver and balance checks. For the four reverse MELANIA legs the replay matches the burn body and recipient to a unique chronological successful Avalanche mint, with nonce read from Ethereum-compatible calldata. For WOLF, each deBridge pair shares an order identifier in finalized Ethereum and Solana records. The five order transactions share a maker. Co-signers, token-account authorities and program instructions explain the execution sequence. Each token-account balance is checked at the later finalized snapshot. Bridge escrow, SOL wrapping, pool inventory, gross quote proceeds, allocated cost, and net profit are different measures.

The reward account is linked to the program by a public investigator. The top-up and outgoing transfer amounts and timing are ledger observations, independent of that attribution. The 19 sampled outflows were observed at 21:16:30–21:16:32 UTC on December 10. They preceded the same day's 22:30:06 UTC top-up. The analysis does not label individual transfers with callout IDs or assume the published sample captures the full account activity.

## Reproduction

Run `python3 scripts/verify.py` against the extracted package. It invokes audited snapshots of bridge, lot, rewards and WOLF replay scripts in a temporary directory, checks expected outputs, verifies source links in the final claim register, and rechecks timing. To rebuild figures run `python3 scripts/illustrations.py` with Pillow and DejaVu Sans installed. To rebuild Pages run `python3 scripts/build_site.py`. The historical analysis CSVs and original classifications are preserved. Earlier scripts that depend on a provider or dated index may require the historical coverage described by their edition.
