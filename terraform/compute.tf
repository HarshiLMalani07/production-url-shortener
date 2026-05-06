# Get latest Ubuntu 22.04 LTS AMI
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]  # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# EC2 Instance
resource "aws_instance" "app" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = var.instance_type
  key_name      = var.ssh_key_name

  subnet_id              = aws_subnet.main.id
  vpc_security_group_ids = [aws_security_group.app.id]

  # Cloud-init for hardening and dependencies
  user_data = base64gzip(file("${path.module}/cloud-init.sh"))

  # Enable monitoring
  monitoring = true

  # Root volume
  root_block_device {
    volume_type           = "gp3"
    volume_size           = 30
    delete_on_termination = true
    encrypted             = true
  }

  tags = {
    Name = "url-shortener-app"
  }

  lifecycle {
    ignore_changes = [ami]
  }
}

# Elastic IP (optional but recommended for stability)
resource "aws_eip" "app" {
  instance = aws_instance.app.id
  domain   = "vpc"

  tags = {
    Name = "url-shortener-eip"
  }

  depends_on = [aws_internet_gateway.main]
}

data "aws_route53_zone" "app" {
  name         = "${var.domain_name}."
  private_zone = false
}

resource "aws_route53_record" "app" {
  zone_id = data.aws_route53_zone.app.zone_id
  name    = var.domain_name
  type    = "A"
  ttl     = 300
  records = [aws_eip.app.public_ip]

  allow_overwrite = true
}
