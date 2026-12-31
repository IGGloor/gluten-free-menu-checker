variable "name" {
  description = "Name used for every resource."
  type        = string
  default     = "forkcast"
}

variable "region" {
  description = "AWS region. us-east-2 is where the Neon database is."
  type        = string
  default     = "us-east-2"
}

variable "image_tag" {
  description = "Tag of the image in ECR to run. deploy.ps1 sets it."
  type        = string
}

variable "gemini_api_key" {
  description = "Google Gemini API key. deploy.ps1 reads it from .env. It ends up in terraform.tfstate, so never commit that file."
  type        = string
  sensitive   = true
}

variable "database_url" {
  description = "Optional PostgreSQL connection string. Empty: no saving or 24-hour cache."
  type        = string
  default     = ""
  sensitive   = true
}

variable "daily_analysis_cap" {
  description = "Menu checks per day. Without a database, each running copy of the function counts separately."
  type        = number
  default     = 20
}
