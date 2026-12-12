# Example businesses

These three inputs are **fictional sample data**, invented for the Reviewsmith demo. They are not real companies.

- Names, addresses, hours, services, ratings and reviews were made up for this repository.
- Phone numbers use the `555-01xx` range reserved for fiction and drama.
- Source URLs point at `example.com`, which is reserved for documentation.
- There are no real logos and no real customer quotes.

Use them to try the generator:

```bash
python -m reviewsmith build-all examples --out out
```

Do not send these previews to anyone as if they were a real business. If you want to generate a preview for a real company, create a new JSON file from public facts you actually collected, and keep that file out of this public repo until the owner agrees.

`grok-samples/` holds **sample output** from a real run of the Grok steps on these fictional businesses (replies plus token usage). See "How Grok is used" in the main README. Replay it with `--replay-grok examples/grok-samples`; no API key needed.
