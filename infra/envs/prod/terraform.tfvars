# Production values. No secrets. ssh_cidr comes from TF_VAR_ssh_cidr.
region        = "us-east-2"
name          = "portfolio-support-copilot-ec2"
instance_type = "t3.small"
key_name      = "portfolio-support-copilot-ec2"
app_port      = 8000
disk_gb       = 20
