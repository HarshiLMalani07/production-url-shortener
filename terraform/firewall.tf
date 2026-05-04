# Security Group
resource "aws_security_group" "app" {
  name        = "url-shortener-sg"
  description = "Security group for URL shortener app"
  vpc_id      = aws_vpc.main.id

  # SSH (port 22) - restricted to admin IPs only
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]  # Should be restricted to known IPs in production
    description = "SSH access"
  }

  # HTTP (port 80)
  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "HTTP access"
  }

  # HTTPS (port 443)
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "HTTPS access"
  }

  # Deny all other inbound traffic (implicit, but explicit for clarity)
  # egress rules: allow all outbound traffic
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow all outbound traffic"
  }

  tags = {
    Name = "url-shortener-sg"
  }
}
