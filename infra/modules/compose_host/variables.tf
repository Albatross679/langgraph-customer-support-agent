variable "name" {
  description = "Name and Project tag of every resource"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
}

variable "key_name" {
  description = "Existing EC2 key pair that may SSH in as ubuntu"
  type        = string
}

variable "ssh_cidr" {
  description = "The only address range allowed to SSH in, such as 203.0.113.7/32"
  type        = string
}

variable "app_port" {
  description = "Public port of the frontend container"
  type        = number
}

variable "disk_gb" {
  description = "Root volume size in GB"
  type        = number
}
