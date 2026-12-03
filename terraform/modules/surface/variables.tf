# AI 수정 허용 설정 값(surface.auto.tfvars.json)의 검증 전용 모듈.
# 공급자(provider)가 없어 자격증명·네트워크 없이 terraform plan/test로 값이 성립하는지만 본다(설계 G7).
# 허용 범위는 ops/catalog.yaml과 같아야 한다(ops/checks/check_surface.py가 대조).

variable "rds_instance_class" {
  description = "RDS Primary·Replica 인스턴스 종류"
  type        = string

  validation {
    condition     = contains(["db.t3.micro", "db.t3.small", "db.t4g.micro", "db.t4g.small"], var.rds_instance_class)
    error_message = "rds_instance_class는 db.t3.micro, db.t3.small, db.t4g.micro, db.t4g.small 중 하나여야 합니다."
  }
}

variable "rds_allocated_storage" {
  description = "RDS 초기 저장공간(GB). 줄이기는 ops-check가 base와 비교해 막는다(grow-only)"
  type        = number

  validation {
    condition     = var.rds_allocated_storage == floor(var.rds_allocated_storage) && var.rds_allocated_storage >= 20 && var.rds_allocated_storage <= 100
    error_message = "rds_allocated_storage는 20 이상 100 이하의 정수(GB)여야 합니다(자동 확장 상한 100GB)."
  }
}
