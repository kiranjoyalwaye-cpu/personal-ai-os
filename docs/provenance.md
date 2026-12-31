# Official source and provenance

The canonical upstream repository is [kiranjoyalwaye-cpu/personal-ai-os](https://github.com/kiranjoyalwaye-cpu/personal-ai-os). The MIT license and applicable copyright notices remain in force. Copyright attribution is not an endorsement of downstream modifications. First-party source files carry SPDX notices to identify their licensing; contributors retain applicable copyrights.

## Verify an official source archive

1. Open the repository's [Official source provenance workflow](https://github.com/kiranjoyalwaye-cpu/personal-ai-os/actions/workflows/provenance.yml). Select a successful run from the canonical repository's `main` branch, and compare the full commit SHA to the version you intend to inspect.
2. Download the `personal-ai-os-source-<commit SHA>` workflow artifact. Extract the outer download to get the actual commit-addressed source ZIP and its companion `.sha256` file. GitHub workflow artifacts expire after 90 days under the current workflow setting.
3. In the extracted directory, verify the archive's SHA-256 fingerprint:

   ```sh
   sha256sum -c personal-ai-os-*.zip.sha256
   ```

4. Use a recent GitHub CLI with the artifact attestation command (authenticate if the CLI requests it). Replace `<commit-sha>` with the full expected commit SHA:

   ```sh
   gh attestation verify personal-ai-os-<commit-sha>.zip --repo kiranjoyalwaye-cpu/personal-ai-os --signer-workflow kiranjoyalwaye-cpu/personal-ai-os/.github/workflows/provenance.yml --source-ref refs/heads/main
   ```

   Verify the resulting signer identity, source repository, source commit digest and workflow. The same command can verify the companion checksum file. A failed verification, unavailable attestation, or different source commit is not evidence of an official build. Never substitute a checksum from an unknown source for a trusted attestation.

The workflow packages the tracked commit with `git archive`, computes SHA-256 and uses GitHub Actions keyless Sigstore provenance. Its identity is the canonical repository workflow, not a separate personal signing key. It runs only for the canonical repository and the trusted main ref, not pull requests or forks. It does not package untracked runtime state, secrets, virtual environments or local data. The packaged artifact is source code, not a compiled binary or an independently audited security guarantee.

A local checksum can also be generated without GitHub or any credentials:

```sh
python scripts/source_archive.py --output /tmp/paios-source --ref HEAD
```

A locally generated checksum alone is not an official attestation. Archive bytes can differ across Git versions or archive-generation parameters; verify the distributed file against its actual attestation and fingerprint. To inspect commit signatures independently, use GitHub's commit details or `git log --show-signature` from a trusted checkout; this project does not claim every historical commit is signed.

## Limits and privacy

MIT permits lawful reuse, modification and redistribution subject to its notice requirements. SPDX notices, fingerprints, commit identity and attestations can identify an unchanged published artifact or its build provenance. They cannot prevent misuse, identify a person who copied or altered source, establish who ran software, or prove how it was used. A modified copy will have a different digest and may carry its own legitimate provenance. No tracking identifier, phone-home behavior, hidden telemetry, backdoor or remote disabling mechanism is introduced.
