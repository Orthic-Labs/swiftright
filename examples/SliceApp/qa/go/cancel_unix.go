//go:build !windows

package qa

import (
	"os"
	"syscall"
)

func stopDriver(p *os.Process) error { return p.Signal(syscall.SIGTERM) }
