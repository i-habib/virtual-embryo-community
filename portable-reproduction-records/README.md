# Move a MethodCard and RunLog with the artifact they describe

I recorded the public [VEC Wrapped HTML](https://github.com/i-habib/virtual-embryo-community/blob/4f8f15d/vec-wrapped/dist/index.html) with Arnav Mana’s [MethodCard](https://github.com/random-guy-05/vec-toolkit/tree/bc2e0e5b3e7ff7700712650b7a9f47dc0b80a2fd/tools/methodcard) and [RunLog](https://github.com/random-guy-05/vec-toolkit/tree/bc2e0e5b3e7ff7700712650b7a9f47dc0b80a2fd/tools/runlog). I copied the release folder to another location. Both verifiers still looked up the artifact by its original absolute path. Once that path was unavailable, they reported the artifact missing even though the recipient had the exact file.

`export_records.py` checks the stated size and SHA-256 of every referenced artifact inside the release folder. It writes copies of both records with paths relative to that folder. You can then use the ordinary MethodCard and RunLog commands from the recipient’s bundle root.

| Recipient check | MethodCard | RunLog |
| --- | --- | --- |
| Original records, author directory unavailable | Missing (3) | `MISSING` (1) |
| Relative records, original bytes | `PASS` (0) | `OK` (0) |
| Relative records, HTML comment appended | SHA-256 mismatch (3) | `CHANGED` (1) |

## Export and verify

On the author's machine, start with a bundle that contains the artifacts and the original metadata. The paths in the originals must resolve inside the bundle. Relative input paths are interpreted from that root. This tool requires Python 3.11 or newer.

```bash
python3 portable-reproduction-records/export_records.py bundle \
  --methodcard bundle/methodcard.json --runlog bundle/runs.jsonl
```

Send the artifacts and the generated `bundle/portable-records/` folder. From the root of the received bundle, with MethodCard and RunLog installed, run:

```bash
vec-methodcard validate --card portable-records/methodcard.json
vec-runlog verify --ledger portable-records/runs.jsonl
```

I checked these commands with the linked toolkit revision and Python 3.12 on Linux. Both original metadata hashes stayed identical after export. The change covers stored artifact paths. Review the remaining notes, commands, environment fields and metrics before sharing, since the tool copies them verbatim. Keep the original records for the author’s internal history.
