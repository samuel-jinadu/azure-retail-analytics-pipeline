variable "vm_name" {
  description = "The name of the simulated legacy store container"
  type        = string
  default     = "legacy-store-vm"
}

variable "oauth_host" {
  description = "Local Entra emulator URL"
  type        = string
  default     = "https://localhost:8443"
}

variable "fabric_host" {
  description = "Local Fabric emulator URL"
  type        = string
  default     = "https://localhost:9443"
}

variable "tenant_id" {
  type    = string
  default = "6f89cf12-978b-4d23-ac18-9ef0c127cf87"
}

variable "client_id" {
  type    = string
  default = "00d88624-f0d7-46f6-a641-6232c2608928"
}

variable "client_secret" {
  type      = string
  sensitive = true
  default   = "daemon-app-secret"
}
