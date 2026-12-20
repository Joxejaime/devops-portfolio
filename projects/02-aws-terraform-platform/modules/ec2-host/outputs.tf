output "public_ip" {
  description = "Elastic IP. It stays the same when the server is replaced."
  value       = aws_eip.this.public_ip
}

output "instance_id" {
  value = aws_instance.this.id
}
