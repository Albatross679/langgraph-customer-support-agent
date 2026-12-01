terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region
}

module "host" {
  source        = "../../modules/compose_host"
  name          = var.name
  instance_type = var.instance_type
  key_name      = var.key_name
  ssh_cidr      = var.ssh_cidr
  app_port      = var.app_port
  disk_gb       = var.disk_gb
}

# The security group was created by the earlier provisioning script. Adopt it instead of
# creating a second one with the same name.
import {
  to = module.host.aws_security_group.host
  id = "sg-0e2f4dda139f012ce"
}
