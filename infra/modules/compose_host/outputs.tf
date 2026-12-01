output "instance_id" {
  value = aws_instance.host.id
}

output "public_ip" {
  value = aws_instance.host.public_ip
}

output "url" {
  value = "http://${aws_instance.host.public_ip}:${var.app_port}"
}

output "security_group_id" {
  value = aws_security_group.host.id
}

output "settings_path" {
  description = "SSM Parameter Store path the host reads worker settings from"
  value       = "/${var.name}/worker"
}
