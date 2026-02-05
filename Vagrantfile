# Vagrantfile to spin up a Kali-like VM and run the repo provisioner
Vagrant.configure("2") do |config|
  config.vm.box = "kalilinux/rolling"
  config.vm.hostname = "dig-one-vm"

  # Forward ports for local access
  config.vm.network "forwarded_port", guest: 5000, host: 5000
  config.vm.network "forwarded_port", guest: 80, host: 8080
  config.vm.network "forwarded_port", guest: 443, host: 8443

  # Synced folder: mount repo into /vagrant in the VM
  config.vm.synced_folder ".", "/vagrant", owner: "vagrant", group: "vagrant"

  config.vm.provider "virtualbox" do |vb|
    vb.memory = 2048
    vb.cpus = 2
  end

  # Provision: run the repository's provision script inside VM
  config.vm.provision "shell", inline: <<-SHELL
    set -e
    # Ensure script is executable
    chmod +x /vagrant/deploy/provision_kali.sh || true
    # Run provisioner in the VM. Use placeholders for domain/email and skip certs by default.
    /vagrant/deploy/provision_kali.sh "localhost" "root@localhost" --init-secrets --skip-cert
  SHELL
end
