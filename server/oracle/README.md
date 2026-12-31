# Oracle web server (move phase 2)

| File | Use |
|---|---|
| `cloud-init.yaml` | "Oracle web server - first boot (cloud-init)", pasted when creating the VM |
| `setup.sh` | Full server setup, safe to re-run |
| `certs/` | Cloudflare Origin certificates (public part only), added after the first run, one per host in `HOSTS` in `setup.sh` |

## Owner steps
1. Create the VM: Ubuntu 24.04, `VM.Standard.A1.Flex`, 1 OCPU, 6 GB, 50 GB boot volume, public IPv4, cloud-init pasted. Security list allows TCP 22, 80, 443.
2. Add secrets `ORACLE_SSH_KEY` and `ORACLE_HOST` (secret, not variable: logs are public).
3. Run workflow **Oracle server setup**.
4. Weekly backup: Storage > Backup policies > create a policy (weekly incremental, keep 4 weeks), assign it to the boot volume. Stays within the 5 free backups. Do not use the Gold/Silver presets (they exceed 5).

## Capacity retry (`oracle-capacity.yml`)
Runs the saved stack `web-stack` every 30 minutes (looping inside each run) until the VM exists, then turns itself off.

Oracle setup: Identity & Security > Domains > Default: user `stack-retry`, group `stack-retry` containing only that user, an API key on that user. Policy in the root compartment:

```
Allow group stack-retry to use orm-stacks in tenancy
Allow group stack-retry to manage orm-jobs in tenancy
Allow group stack-retry to manage instance-family in tenancy
Allow group stack-retry to use virtual-network-family in tenancy
Allow group stack-retry to manage volume-family in tenancy
Allow group stack-retry to read app-catalog-listing in tenancy
Allow group stack-retry to inspect compartments in tenancy
```

Secrets: `OCI_USER_OCID`, `OCI_TENANCY_OCID`, `OCI_FINGERPRINT`, `OCI_PRIVATE_KEY`, `OCI_STACK_OCID`.
Once the VM runs, delete the API key in Oracle and these five secrets.

## Origin certificates (no private key leaves the server)
1. Download artifact `origin-csr` from the workflow run.
2. For each CSR (seven hosts: the six `wp.` hosts and the `mcb.` host, all listed in `HOSTS` in `setup.sh`): Cloudflare > the zone > SSL/TLS > Origin Server > Create certificate > "Use my private key and CSR".
3. Commit each certificate as `certs/wp.<domain>.pem` and run the workflow again.
4. SSL mode Full (strict) and the `wp.` DNS records change in phase 3, after the owner's yes.

## Notes
- Firewall uses Oracle's preinstalled iptables rules, not ufw (ufw can stop the VM from booting).
- Memory must stay above 20% (with CPU and network also under 20% for 7 days, Oracle may reclaim the VM). Record the workflow's memory line here; re-check once the sites are restored. Never generate fake load.
