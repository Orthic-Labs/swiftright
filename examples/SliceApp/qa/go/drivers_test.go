package qa

import (
	"bytes"
	"context"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"strings"
	"testing"
	"time"
)

func receipt(data []byte, platform, name string, checks map[string]any) error {
	var r map[string]any
	d := json.NewDecoder(bytes.NewReader(data))
	if err := d.Decode(&r); err != nil {
		return fmt.Errorf("invalid receipt: %w", err)
	}
	if err := d.Decode(new(any)); err != io.EOF {
		return fmt.Errorf("trailing receipt data")
	}
	base := map[string]any{"ok": true, "platform": platform, "case": name}
	for k, v := range checks {
		base[k] = v
	}
	for path, want := range base {
		var value any = r
		for _, part := range strings.Split(path, ".") {
			obj, ok := value.(map[string]any)
			if !ok {
				return fmt.Errorf("missing %s", path)
			}
			value, ok = obj[part]
			if !ok {
				return fmt.Errorf("missing %s", path)
			}
		}
		if want == "HASH" {
			hash, ok := value.(string)
			if !ok || len(hash) != 64 || strings.Trim(hash, "0123456789abcdefABCDEF") != "" {
				return fmt.Errorf("invalid hash %s", path)
			}
			continue
		}
		if n, ok := want.(int); ok {
			want = float64(n)
		}
		if !reflect.DeepEqual(value, want) {
			return fmt.Errorf("unexpected %s", path)
		}
	}
	commit, ok := r["commit"].(string)
	if !ok || len(commit) != 40 {
		return fmt.Errorf("missing commit")
	}
	if _, err := hex.DecodeString(commit); err != nil {
		return fmt.Errorf("invalid commit")
	}
	if diag, ok := r["diagnostics"].([]any); !ok || len(diag) != 0 {
		return fmt.Errorf("diagnostics present or missing")
	}
	return nil
}

func drive(t *testing.T, platform, name string, checks map[string]any) {
	t.Helper()
	if os.Getenv("SLICEAPP_QA_RUN") != "1" {
		t.Skip("BLOCKED: explicit SDK QA run required")
	}
	wantPlatform := map[string]string{"macos": "darwin", "windows": "windows"}[platform]
	if runtime.GOOS != wantPlatform {
		t.Fatal("wrong platform")
	}
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	lock := filepath.Join(root, ".build", "qa-driver.lock")
	if err := os.MkdirAll(filepath.Dir(lock), 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.Mkdir(lock, 0700); err != nil {
		t.Fatal("QA driver already locked or lock unavailable")
	}
	t.Cleanup(func() {
		if err := os.Remove(lock); err != nil {
			t.Errorf("release QA lock: %v", err)
		}
	})
	data, err := os.MkdirTemp(filepath.Join(root, ".build"), "qa-run-")
	if err != nil {
		t.Fatal(err)
	}
	cleanupVerified := false
	t.Cleanup(func() {
		if !cleanupVerified {
			t.Errorf("QA data retained for recovery: %s", data)
			return
		}
		if err := os.RemoveAll(data); err != nil {
			t.Errorf("remove private QA data: %v", err)
		}
	})
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Minute)
	defer cancel()
	head, err := exec.CommandContext(ctx, "git", "-C", root, "rev-parse", "HEAD").Output()
	if err != nil {
		cleanupVerified = true
		t.Fatal("cannot identify the checkout commit")
	}
	commit := strings.TrimSpace(string(head))
	if len(commit) != 40 {
		cleanupVerified = true
		t.Fatal("invalid checkout commit")
	}
	checks["commit"] = commit
	var cmd *exec.Cmd
	if platform == "macos" {
		cmd = exec.CommandContext(ctx, "/bin/sh", "qa/drive-mac.sh", name)
	} else {
		cmd = exec.CommandContext(ctx, `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe`, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", "qa/drive-windows.ps1", name)
	}
	cmd.Cancel = func() error { return stopDriver(cmd.Process) }
	cmd.WaitDelay = 90 * time.Second
	cmd.Dir = root
	cmd.Env = append(os.Environ(), "SLICEAPP_QA_DATA="+data, "RIGHT_RELEASE_QA_STAGE=source", "SLICEAPP_QA_MANAGED=1", "RIGHT_RELEASE_QA_COMMIT="+commit)
	cmd.Stderr = os.Stderr
	stdout, err := cmd.Output()
	cleanupVerified = cmd.Process == nil
	if cmd.Process != nil {
		if platform == "macos" {
			cleanupErr := checkVMRecovery(data, cmd.Process.Pid, err != nil, name)
			cleanupVerified = cleanupErr == nil
			if cleanupErr != nil {
				t.Errorf("VM cleanup unconfirmed: %v", cleanupErr)
			}
		} else {
			cleanupErr := checkWindowsRecovery(root, data, name)
			cleanupVerified = cleanupErr == nil
			if cleanupErr != nil {
				t.Errorf("Windows cleanup unconfirmed: %v", cleanupErr)
			}
		}
	}
	if err != nil {
		t.Fatalf("driver failed: %v", err)
	}
	if err := receipt(stdout, platform, name, checks); err != nil {
		t.Fatalf("driver receipt: %v", err)
	}
}

func TestRejectsInvalidReceipts(t *testing.T) {
	valid := `{"ok":true,"platform":"macos","case":"launch","diagnostics":[],"commit":"0123456789012345678901234567890123456789","rowCount":5}`
	if err := receipt([]byte(valid), "macos", "launch", map[string]any{"rowCount": 5}); err != nil {
		t.Fatal(err)
	}
	for _, data := range []string{`{}`, `{"ok":false}`, `{"ok":true}{}`, `{"ok":true,"platform":"macos","case":"launch","diagnostics":[],"commit":"x"}`} {
		if receipt([]byte(data), "macos", "launch", nil) == nil {
			t.Fatal("invalid receipt accepted")
		}
	}
}

func TestMacosSelfcheck(t *testing.T) {
	drive(t, "macos", "selfcheck", map[string]any{"baseVmPresent": true, "cleanupVerified": true})
}

func TestWindowsSelfcheck(t *testing.T) {
	drive(t, "windows", "selfcheck", map[string]any{"uiaLoaded": true, "dataRootWritable": true, "cleanupVerified": true})
}

func TestMacosBuild(t *testing.T) {
	drive(t, "macos", "build", map[string]any{"build.exeSha256": "HASH", "cleanupVerified": true})
}

func TestWindowsBuild(t *testing.T) {
	drive(t, "windows", "build", map[string]any{"build.exeSha256": "HASH", "build.rendererSha256": "HASH", "cleanupVerified": true})
}

func TestMacosLaunch(t *testing.T) {
	drive(t, "macos", "launch", map[string]any{"windowShown": true, "ready": true, "rowCount": 5, "rowsJson.schema": 1, "quit.clean": true, "cleanupVerified": true})
}

func TestWindowsLaunch(t *testing.T) {
	drive(t, "windows", "launch", map[string]any{"windowShown": true, "windowTitle": "SliceApp", "ready": true, "rowCount": 5, "quit.clean": true, "seedRowsPersisted": true, "cleanupVerified": true})
}

func TestMacosJourney(t *testing.T) {
	drive(t, "macos", "journey", map[string]any{"uiDriven": false, "dataWrittenBy": "driver", "firstRun.windowShown": true, "firstRun.rowCount": 5, "firstRun.quit.terminated": true, "secondRun.windowShown": true, "secondRun.rowCount": 5, "secondRun.quit.terminated": true, "rowsJsonUnchangedByReload": true, "restartKeptData": true, "crashReports": 0, "cleanupVerified": true})
}

func TestWindowsJourney(t *testing.T) {
	drive(t, "windows", "journey", map[string]any{"uiDriven": true, "firstRun.windowShown": true, "firstRun.rowCount": 5, "edit.rowCountAfterInsert": 6, "edit.markerShownInUi": true, "edit.markerInRowsJson": true, "firstRun.quit.clean": true, "firstRun.quit.exitCode": 0, "secondRun.windowShown": true, "secondRun.rowCount": 6, "secondRun.markerShown": true, "secondRun.quit.clean": true, "secondRun.quit.exitCode": 0, "rowsJsonUnchangedByReload": true, "restartKeptData": true, "cleanupVerified": true})
}
