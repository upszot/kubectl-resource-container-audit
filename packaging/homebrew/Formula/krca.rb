class Krca < Formula
  include Language::Python::Virtualenv

  desc "Audit CPU, memory, requests and limits of Kubernetes containers"
  homepage "https://github.com/upszot/kubectl-resource-container-audit"
  url "https://files.pythonhosted.org/packages/e0/7c/8bd3c16579caaa697385981e253f2d30d75eb449d8af53b84f9267bc2f8b/krca-6.0.tar.gz"
  sha256 "0c5eefd077a835fbcb1b0fd731f2cf44fe2bd1ad0f8149cbc454cfa0d40447b5"
  license "GPL-3.0-or-later"

  depends_on "python@3.12"

  resource "tabulate" do
    url "https://files.pythonhosted.org/packages/46/58/8c37dea7bbf769b20d58e7ace7e5edfe65b849442b00ffcdd56be88697c6/tabulate-0.10.0.tar.gz"
    sha256 "e2cfde8f79420f6deeffdeda9aaec3b6bc5abce947655d17ac662b126e48a60d"
  end

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "v#{version}", shell_output("#{bin}/krca --version")
    assert_match "v#{version}", shell_output("#{bin}/kubectl-krca --version")
  end
end
