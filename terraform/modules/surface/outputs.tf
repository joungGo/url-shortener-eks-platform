output "rds_instance_class" {
  description = "검증을 통과한 RDS 인스턴스 종류"
  value       = var.rds_instance_class
}

output "rds_allocated_storage" {
  description = "검증을 통과한 RDS 초기 저장공간(GB)"
  value       = var.rds_allocated_storage
}
