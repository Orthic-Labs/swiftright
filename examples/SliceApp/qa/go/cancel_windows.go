//go:build windows

package qa

import "os"

func stopDriver(p *os.Process) error { return p.Kill() }
