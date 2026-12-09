# Infrastructure de NexaNotes sur AWS (version corrigée, jour 2)
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "eu-west-3"
}

variable "admin_cidr" {
  description = "Plage IP d'administration autorisée (VPN de l'entreprise)"
  type        = string
  default     = "203.0.113.0/24" # plage de documentation RFC 5737, à remplacer
}

data "aws_caller_identity" "current" {}

resource "aws_kms_key" "exports" {
  description             = "Chiffrement du bucket des exports NexaNotes"
  enable_key_rotation     = true
  deletion_window_in_days = 30

  # Politique explicite : seul le compte propriétaire administre la clé (CKV2_AWS_64)
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "AdministrationParLeCompte"
      Effect    = "Allow"
      Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
      Action    = "kms:*"
      Resource  = "*"
    }]
  })
}

resource "aws_s3_bucket" "exports" {
  bucket = "nexanotes-exports-demo"
}

# ACL désactivées : le propriétaire du bucket possède tous les objets (CKV2_AWS_65)
resource "aws_s3_bucket_ownership_controls" "exports" {
  bucket = aws_s3_bucket.exports.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# Plus d'ACL public-read : tout accès public est bloqué
resource "aws_s3_bucket_public_access_block" "exports" {
  bucket                  = aws_s3_bucket.exports.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "exports" {
  bucket = aws_s3_bucket.exports.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.exports.arn
    }
  }
}

resource "aws_s3_bucket_versioning" "exports" {
  bucket = aws_s3_bucket.exports.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "exports" {
  bucket = aws_s3_bucket.exports.id
  rule {
    id     = "expiration-exports"
    status = "Enabled"
    filter {}
    expiration {
      days = 90
    }
    noncurrent_version_expiration {
      noncurrent_days = 30
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

resource "aws_s3_bucket_logging" "exports" {
  bucket        = aws_s3_bucket.exports.id
  target_bucket = "nexanotes-access-logs" # bucket de journalisation centralisé, géré hors de ce dépôt
  target_prefix = "exports/"
}

# SSH limité à la plage d'administration
resource "aws_security_group" "admin" {
  name        = "nexanotes-admin"
  description = "Acces administration depuis le VPN"

  ingress {
    description = "SSH depuis le VPN uniquement"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.admin_cidr]
  }

  egress {
    description = "HTTPS sortant (mises a jour)"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
