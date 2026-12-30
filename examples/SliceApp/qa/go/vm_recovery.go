package qa

import (
	"context"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

// Only a clone recorded by this driver in its private temporary directory
// may be stopped or removed. An unrecorded VM is reported for inspection.
func checkVMRecovery(data string, pid int, failed bool, caseName string) error {
	marker := filepath.Join(data, "vm-owned")
	owned, err := os.ReadFile(marker)
	if os.IsNotExist(err) {
		if failed && (caseName == "launch" || caseName == "journey") {
			return fmt.Errorf("failed driver left no ownership record for sliceapp-qa-%d; inspect the VM inventory", pid)
		}
		return nil
	}
	name := fmt.Sprintf("sliceapp-qa-%d", pid)
	tart := os.Getenv("SLICEAPP_QA_TART")
	if tart == "" {
		tart = "/Volumes/D/tart-install/dl/tart.app/Contents/MacOS/tart"
	}
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()
	run := func(args ...string) error {
		cmd := exec.CommandContext(ctx, tart, args...)
		cmd.Env = os.Environ()
		if os.Getenv("TART_HOME") == "" {
			cmd.Env = append(cmd.Env, "TART_HOME=/Volumes/D/tart-home")
		}
		return cmd.Run()
	}
	if err != nil || strings.TrimSpace(string(owned)) != name {
		return fmt.Errorf("invalid VM ownership record")
	}
	if err := run("stop", name); err != nil {
		return fmt.Errorf("stop owned VM %s: %w", name, err)
	}
	if err := run("delete", name); err != nil {
		return fmt.Errorf("delete owned VM %s: %w", name, err)
	}
	if run("get", name) == nil {
		return fmt.Errorf("owned VM %s remains", name)
	}
	return nil
}
