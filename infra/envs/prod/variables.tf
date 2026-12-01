variable "region" {
  type = string
}

variable "name" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "key_name" {
  type = string
}

variable "ssh_cidr" {
  description = "Deploy machine's address as a /32. Pass it with TF_VAR_ssh_cidr, not in a file"
  type        = string
}

variable "app_port" {
  type = number
}

variable "disk_gb" {
  type = number
}
