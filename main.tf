terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "region" {
  type    = string
  default = "eu-north-1"
}
variable "bucket_name" {
  type = string
}
variable "glue_role_arn" {
  type = string
}
variable "deployment_name" {
  type    = string
  default = "banking_rebuild"
  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{0,31}$", var.deployment_name))
    error_message = "Use a lowercase catalog prefix with up to 32 characters."
  }
}

provider "aws" {
  region = var.region
}

resource "aws_s3_bucket" "lake" {
  bucket = var.bucket_name
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_glue_catalog_database" "layer" {
  for_each = toset(["silver", "gold"])
  name     = "${var.deployment_name}_${each.key}"
}

resource "aws_s3_object" "asset" {
  for_each = {
    "scripts/rebuild.py"  = "${path.module}/../glue/rebuild.py"
    "scripts/rebuild.sql" = "${path.module}/../sql/rebuild.sql"
    "scripts/forecast.py" = "${path.module}/../model/simulated_cashflows_v3.py"
  }
  bucket = aws_s3_bucket.lake.id
  key    = each.key
  source = each.value
  etag   = filemd5(each.value)
}

resource "aws_glue_job" "rebuild" {
  name              = "${var.deployment_name}-bronze-to-gold"
  role_arn          = var.glue_role_arn
  glue_version      = "5.0"
  worker_type       = "G.1X"
  number_of_workers = 2
  timeout           = 15
  max_retries       = 0

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_bucket.lake.id}/${aws_s3_object.asset["scripts/rebuild.py"].key}"
    python_version  = "3"
  }

  default_arguments = {
    "--enable-glue-datacatalog" = "true"
    "--BRONZE_URI"              = "s3://${aws_s3_bucket.lake.id}/bronze"
    "--OUTPUT_URI"              = "s3://${aws_s3_bucket.lake.id}/derived"
    "--SQL_URI"                 = "s3://${aws_s3_bucket.lake.id}/${aws_s3_object.asset["scripts/rebuild.sql"].key}"
    "--DATABASE"                = var.deployment_name
  }

  depends_on = [aws_glue_catalog_database.layer, aws_s3_bucket_public_access_block.lake]
}

resource "aws_athena_workgroup" "reporting" {
  name = replace(var.deployment_name, "_", "-")
  configuration {
    enforce_workgroup_configuration = true
    result_configuration {
      output_location = "s3://${aws_s3_bucket.lake.id}/athena-results/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

output "glue_job_name" {
  value = aws_glue_job.rebuild.name
}

output "athena_workgroup" {
  value = aws_athena_workgroup.reporting.name
}
