package qa

import (
	"context"
	"fmt"
	"os/exec"
	"path/filepath"
	"time"
)

func checkWindowsRecovery(root, data, name string) error {
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	exe := filepath.Join(root, ".build", "msix-stage", "SliceApp.exe")
	cmd := exec.CommandContext(ctx, "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
		"-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
		"-File", filepath.Join(root, "qa", "recover-windows.ps1"),
		"-Data", data, "-ExpectedExe", exe, "-Case", name)
	if out, err := cmd.CombinedOutput(); err != nil {
		return fmt.Errorf("%w: %s", err, out)
	}
	return nil
}
