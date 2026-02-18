class Appctl < Formula
  desc "Batch manage macOS applications from the command line"
  homepage "https://github.com/learnor/appctl"
  url "https://github.com/learnor/appctl/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "e9340f241bad04dcf6ac04a4294fb5b11d198e6aacf34a01392cb6c89998563e"
  license "MIT"

  def install
    # Install the appctl Python package into libexec (Homebrew isolation convention)
    libexec.install "src/appctl"

    # Create a wrapper script that sets PYTHONPATH and invokes python3
    (bin/"appctl").write <<~EOS
      #!/bin/bash
      export PYTHONPATH="#{libexec}:$PYTHONPATH"
      exec python3 -c "from appctl.cli import main; main()" "$@"
    EOS
  end

  test do
    system "#{bin}/appctl", "--help"
  end
end
