# Infrastructure and releases

Production is one Ubuntu EC2 instance in us-east-2 that runs `release/compose.yaml`. Terraform in this folder creates the instance and everything it needs. `.github/workflows/deploy.yml` builds the three images, applies Terraform, and promotes the images on the host.

The demo is synthetic: a fake physical-media store with simulated refunds. There is no payment provider, customer authentication or employee authorization. Never load real customer data.

## Layout

| Path | What it holds |
|---|---|
| `modules/compose_host/` | The EC2 instance, its security group, and an instance role that may read the host's settings from SSM Parameter Store. `cloud-init.yaml` installs Docker and the AWS CLI on first boot. |
| `envs/prod/` | Production's call of the module. `backend.tf` keeps state in S3, `terraform.tfvars` holds the values, and `.terraform.lock.hcl` pins the provider. |
| `release/compose.yaml` | The production Compose file. Every app container runs an immutable digest from `release.env`. |
| `release/promote.sh` | Runs on the host. Installs a release, migrates the database, checks health, and rolls back on failure. |
| `release/write_env.sh` | Runs on the host. Writes the host's `.env` from SSM Parameter Store. |
| `release/verified_known_hosts.sh` | Runs on the deploy runner. Trusts the host key only when it matches the fingerprint on the instance console. |

## State as of this layout change

A read-only check on 2026-11-30 found no instance tagged `portfolio-support-copilot-ec2`, and the previously recorded instance `i-061f12bce30cfa151` no longer exists. The security group `sg-0e2f4dda139f012ce` and the key pair `portfolio-support-copilot-ec2` remain. `envs/prod/main.tf` imports that security group. A read-only `terraform plan` with a local backend showed one import, four resources to add (the instance, its role, the role's policy and the instance profile), nothing to change and nothing to destroy. Nothing has been applied.

## One-time operator setup

1. Create the state bucket `portfolio-support-copilot-tfstate` in us-east-2 with versioning on. `backend.tf` names it.
2. Store the worker's settings as SecureString parameters under `/portfolio-support-copilot-ec2/worker/`. `OPENROUTER_API_KEY` is required. `OPENROUTER_MODEL`, `OPENROUTER_EMBEDDING_MODEL` and `OPENROUTER_BASE_URL` are optional. The parameter name after the last `/` becomes the variable name.
3. In the repository's `production` environment, set required reviewers and a deployment policy that allows only `main`. The workflow refuses to run without both.
4. Add these to the `production` environment:
   - secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` for an identity that may apply this Terraform and edit the security group's rules,
   - secret `EC2_SSH_KEY`, the private key of the `portfolio-support-copilot-ec2` key pair,
   - variable `DEPLOY_SSH_CIDR`, the one address range that keeps SSH access, such as `203.0.113.7/32`.

## Promotion

Run "Approved EC2 promotion" with the full SHA of a merged `main` commit. It:

1. checks the environment protection and that the commit is on `main`,
2. runs every job of `test.yml` on that commit,
3. builds `-server`, `-worker` and `-frontend` images, pushes them to GHCR, and records their digests,
4. waits for a required reviewer, then applies `envs/prod`,
5. opens SSH to the runner's own address, checks the host key against the instance console, and closes SSH again at the end,
6. copies `release/` and `db/` to `/opt/portfolio-support-copilot/incoming/`, writes `.env`, and runs `promote.sh` with the three digests.

`promote.sh` saves the current `compose.yaml`, `db/` and `release.env` in `previous/`, installs the incoming ones, pulls the images, applies migrations, starts the new containers, and waits up to 60 seconds for `/api/ready` and the worker's `arq --check`. When any step fails it restores `previous/` and starts the previous digests again. A failed rollback exits with "operator intervention required".

The first release on a new host has nothing to roll back to. Run the workflow with `first_release` checked only then. `promote.sh` refuses `PROMOTE_FIRST_RELEASE=1` once `release.env` exists, and refuses to run without it before then.

Migrations run before the new containers start, and a rollback runs the previous images on the migrated database. So every migration must work with the release before it. Never wipe the database or rewrite refund history to make a release succeed.

## Local checks

```bash
terraform -chdir=infra/envs/prod init -backend=false && terraform -chdir=infra/envs/prod validate
```

```bash
shellcheck infra/release/*.sh && uvx pytest infra/release
```

`release/test_promote.py` runs `promote.sh` with stand-in `docker`, `curl` and `sleep` commands. It checks the script's decisions, not a real host.
