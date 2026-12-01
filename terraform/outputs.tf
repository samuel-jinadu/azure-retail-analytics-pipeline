output "container_id" {
  value = docker_container.legacy_store_vm.id
}

output "exec_command" {
  value = "docker exec -it ${var.vm_name} bash"
}

output "trigger_manual_upload" {
  value = "docker exec ${var.vm_name} /usr/local/bin/upload_sales.sh"
}
