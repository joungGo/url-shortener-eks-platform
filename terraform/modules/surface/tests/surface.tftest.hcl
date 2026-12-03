# 값 검증 규칙 시험: 좋은 값은 통과, 나쁜 값 3종은 변수 검증에서 실패해야 한다.
# 공급자가 없으므로 mock_provider 없이 자격증명 없이 돈다.

variables {
  rds_instance_class    = "db.t3.micro"
  rds_allocated_storage = 20
}

run "current_values_pass" {
  command = plan
  assert {
    condition     = output.rds_allocated_storage == 20
    error_message = "현재 값이 그대로 나와야 합니다."
  }
}

run "larger_storage_passes" {
  command = plan
  variables {
    rds_allocated_storage = 40
  }
}

run "unknown_instance_class_fails" {
  command = plan
  variables {
    rds_instance_class = "db.r5.4xlarge"
  }
  expect_failures = [var.rds_instance_class]
}

run "storage_over_limit_fails" {
  command = plan
  variables {
    rds_allocated_storage = 500
  }
  expect_failures = [var.rds_allocated_storage]
}

run "fractional_storage_fails" {
  command = plan
  variables {
    rds_allocated_storage = 25.5
  }
  expect_failures = [var.rds_allocated_storage]
}
