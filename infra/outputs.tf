output "url" {
  description = "The app's public address."
  value       = aws_lambda_function_url.app.function_url
}

output "repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "log_group" {
  value = aws_cloudwatch_log_group.app.name
}
