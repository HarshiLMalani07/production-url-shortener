output "ec2_instance_id" {
  description = "EC2 instance ID"
  value       = aws_instance.app.id
}

output "ec2_public_ip" {
  description = "EC2 public IP address"
  value       = aws_instance.app.public_ip
}

output "security_group_id" {
  description = "Security group ID"
  value       = aws_security_group.app.id
}

output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "Subnet ID"
  value       = aws_subnet.main.id
}

output "instance_dns" {
  description = "Instance public DNS"
  value       = aws_instance.app.public_dns
}

output "ssh_command" {
  description = "SSH command to connect to the instance"
  value       = "ssh -i /path/to/key.pem ubuntu@${aws_instance.app.public_ip}"
}

output "route53_zone_id" {
  description = "Route53 hosted zone ID for the application domain"
  value       = data.aws_route53_zone.app.zone_id
}

output "application_fqdn" {
  description = "Application DNS name"
  value       = aws_route53_record.app.fqdn
}
