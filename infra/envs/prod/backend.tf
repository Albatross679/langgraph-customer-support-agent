# State lives in S3, outside git. Create the bucket once, with versioning, before terraform init.
terraform {
  backend "s3" {
    bucket       = "portfolio-support-copilot-tfstate"
    key          = "prod/terraform.tfstate"
    region       = "us-east-2"
    encrypt      = true
    use_lockfile = true
  }
}
