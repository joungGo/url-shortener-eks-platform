# terraform ecr.tf

# resource "aws_ecr_repository" "app" {
#   name = var.project_name
#
#   image_tag_mutability = "IMMUTABLE"
#
#   image_scanning_configuration {
#     scan_on_push = true # push 시 자동 취약점 스캔
#   }
#
#   encryption_configuration {
#     encryption_type = "AES256" #
#   }
#
#   force_delete = true
#
#   tags = {
#     Name      = "${var.project_name}-ecr"
#     Eviroment = "production"
#   }
# }
#
# # Lifecycle Policy
# resource "aws_ecr_lifecycle_policy" "app" {
#   repository = aws_ecr_repository.app.name
#
#   policy = jsonencode({
#     rules = [
#       {
#         rulePriority = 1
#         description  = "최신 30개 이미지 유지"
#         selection = {
#           tagStatus     = "tagged"
#           tagPrefixList = ["sha-"] # Git SHA 태그만 대상
#           countType     = "imageCountMoreThan" # 초과하면 삭제 시작
#           countNumber   = 30
#         }
#         action = { type = "expire" }
#       },
#       {
#         rulePriority = 2
#         description  = "untagged 이미지 1일 후 삭제"
#         selection = {
#           tagStatus   = "untagged"
#           countType   = "sinceImagePushed" # push된 시간 기준으로 시간 계산
#           countUnit   = "days"
#           countNumber = 1
#         }
#         action = { type = "expire" }
#       }
#     ]
#   })
# }

# --- 모듈 사용 ver.-------------------------
# ECR Repository — terraform-aws-modules/ecr/aws
module "ecr" {
  source  = "terraform-aws-modules/ecr/aws"
  version = "3.2.1"

  repository_name                 = var.project_name
  repository_image_tag_mutability = "IMMUTABLE"
  repository_image_scan_on_push   = true
  repository_encryption_type      = "AES256"
  # 운영 저장소는 이미지가 남아 있으면 Terraform destroy를 중단한다.
  repository_force_delete = var.environment != "production"

  repository_lifecycle_policy = jsonencode({
    rules = [
      # 현재 배포본과 롤백 후보는 오래된 SHA여도 pull 가능해야 한다.
      # 태그가 있는 이미지는 자동 만료하지 않고, 수동 정리 전에 배포 상태를 확인한다.
      {
        rulePriority = 1
        description  = "untagged 이미지 1일 후 삭제"
        selection = {
          tagStatus   = "untagged"
          countType   = "sinceImagePushed"
          countUnit   = "days"
          countNumber = 1
        }
        action = { type = "expire" }
      }
    ]
  })

  tags = {
    Name        = "${var.project_name}-ecr"
    Environment = var.environment
  }
}
