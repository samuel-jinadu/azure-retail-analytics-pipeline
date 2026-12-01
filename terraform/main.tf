terraform {
  required_version = ">= 1.0"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

provider "docker" {}

resource "docker_image" "ubuntu" {
  name         = "ubuntu:22.04"
  keep_locally = true
}

resource "docker_container" "legacy_store_vm" {
  name  = var.vm_name
  image = docker_image.ubuntu.image_id

  # Shares localhost network so the container can reach https://localhost:8443 and :9443
  network_mode = "host"

  env = [
    "OAUTH_HOST=${var.oauth_host}",
    "FABRIC_HOST=${var.fabric_host}",
    "TENANT_ID=${var.tenant_id}",
    "CLIENT_ID=${var.client_id}",
    "CLIENT_SECRET=${var.client_secret}"
  ]

  # Mount the cloud-init setup script into the container
  upload {
    content = file("${path.module}/cloud-init.sh")
    file    = "/usr/local/bin/cloud-init.sh"
  }

  # Run setup script on boot and keep cron running in the foreground
  command = [
    "/bin/bash",
    "-c",
    "chmod +x /usr/local/bin/cloud-init.sh && /usr/local/bin/cloud-init.sh && cron -f"
  ]
}
