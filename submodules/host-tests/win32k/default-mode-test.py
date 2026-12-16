# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     An XDDM display without stored settings starts in the resolution the firmware left
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define _In_
#define _Inout_
#define _Out_
#define NTAPI
#define TRUE 1
#define FALSE 0
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s\n", #x); exit(1); } } while (0)
#define TRACE(...) ((void)0)
#define ERR(...) ((void)0)
#define _SEH2_TRY if (1)
#define _SEH2_EXCEPT(x) else
#define _SEH2_END
#define NT_SUCCESS(s) ((s) >= 0)
#define STATUS_SUCCESS 0
#define PagedPool 1
#define GDITAG_DEVMODE 0
#define RtlZeroMemory(p, n) memset(p, 0, n)
#define RtlCopyMemory memcpy
#define ExAllocatePoolZero(t, n, g) calloc(1, n)
#define DM_POSITION 0x20
#define DM_DISPLAYORIENTATION 0x80
#define DM_BITSPERPEL 0x40000
#define DM_PELSWIDTH 0x80000
#define DM_PELSHEIGHT 0x100000
#define DM_DISPLAYFREQUENCY 0x400000
#define DM_PANNINGWIDTH 0x8000000
#define DM_PANNINGHEIGHT 0x10000000
typedef void VOID, *PVOID;
typedef int BOOL;
typedef unsigned char BOOLEAN;
typedef int32_t LONG, NTSTATUS;
typedef uint32_t ULONG;
typedef uint16_t WORD;
typedef uintptr_t ULONG_PTR;
typedef struct { LONG x, y; } POINTL;
typedef struct
{
    WORD dmSize, dmDriverExtra;
    ULONG dmFields, dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFrequency;
    ULONG dmPanningWidth, dmPanningHeight, dmDisplayOrientation;
    POINTL dmPosition;
} DEVMODEW, *PDEVMODEW;
typedef struct { ULONG dwFlags; PDEVMODEW pdm; } DEVMODEENTRY;
typedef struct { ULONG cDevModes; DEVMODEENTRY *pDevModeList; BOOLEAN WddmDevice; } GRAPHICS_DEVICE, *PGRAPHICS_DEVICE;
typedef struct { ULONG HorizontalResolution, VerticalResolution; } LOADER_PARAMETER_FRAMEBUFFER, *PLOADER_PARAMETER_FRAMEBUFFER;

static DEVMODEW Stored;
static LOADER_PARAMETER_FRAMEBUFFER Firmware;
static BOOL HasFirmware;
static BOOL LDEVOBJ_bBuildDevmodeList(PGRAPHICS_DEVICE p) { return TRUE; }
static NTSTATUS EngpGetDisplayDriverParameters(PGRAPHICS_DEVICE p, PDEVMODEW pdm) { *pdm = Stored; return STATUS_SUCCESS; }
static BOOLEAN InbvGetGopFrameBufferInfo(PLOADER_PARAMETER_FRAMEBUFFER p) { if (HasFirmware) *p = Firmware; return HasFirmware; }
'''

MAIN = r'''
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))
typedef struct { ULONG w, h, b, f; } MODE;
static int Cases, Failures;
static void Check(const char *Name, const MODE *Modes, ULONG Count, BOOLEAN Wddm, const DEVMODEW *Request, BOOL Closest, ULONG w, ULONG h, ULONG b)
{
    DEVMODEW List[16], Asked = { 0 }, *pdm = NULL;
    DEVMODEENTRY Entries[16];
    GRAPHICS_DEVICE Device = { Count, Entries, Wddm };
    ULONG i;
    BOOL Found;

    memset(List, 0, sizeof(List));
    for (i = 0; i < Count; i++)
    {
        List[i].dmSize = sizeof(DEVMODEW);
        List[i].dmPelsWidth = Modes[i].w;
        List[i].dmPelsHeight = Modes[i].h;
        List[i].dmBitsPerPel = Modes[i].b;
        List[i].dmDisplayFrequency = Modes[i].f;
        Entries[i].pdm = &List[i];
    }
    if (Request)
        Asked = *Request;
    Found = LDEVOBJ_bProbeAndCaptureDevmode(&Device, &Asked, &pdm, Closest);
    Cases++;
    if (!Found || pdm->dmPelsWidth != w || pdm->dmPelsHeight != h || pdm->dmBitsPerPel != b)
    {
        Failures++;
        printf("FAIL %s: got %ux%ux%u, should be %ux%ux%u\n", Name, Found ? pdm->dmPelsWidth : 0,
               Found ? pdm->dmPelsHeight : 0, Found ? pdm->dmBitsPerPel : 0, w, h, b);
    }
    free(pdm);
}
int main(void)
{
    static const MODE ByDepth[] = { { 1024, 768, 32, 60 }, { 1280, 1024, 32, 60 }, { 1024, 768, 16, 60 }, { 1280, 1024, 16, 60 },
                                    { 1024, 768, 8, 60 }, { 1280, 1024, 8, 60 }, { 1920, 1200, 8, 60 } };
    static const MODE BySize[] = { { 1024, 768, 8, 60 }, { 1024, 768, 16, 60 }, { 1024, 768, 32, 60 }, { 1920, 1200, 8, 60 }, { 1920, 1200, 16, 60 } };
    static const MODE Shallow[] = { { 1280, 1024, 32, 60 }, { 1024, 768, 16, 60 }, { 1024, 768, 8, 60 }, { 1920, 1200, 8, 60 } };
    DEVMODEW Request = { 0 };

    HasFirmware = TRUE;
    Firmware.HorizontalResolution = 1024;
    Firmware.VerticalResolution = 768;
    Check("modes listed by depth", ByDepth, COUNT(ByDepth), FALSE, NULL, TRUE, 1024, 768, 32);
    Check("modes listed by size", BySize, COUNT(BySize), FALSE, NULL, TRUE, 1024, 768, 32);
    Check("the firmware size only at a lower depth", Shallow, COUNT(Shallow), FALSE, NULL, TRUE, 1024, 768, 16);

    Firmware.HorizontalResolution = 1000;
    Firmware.VerticalResolution = 750;
    Check("a firmware size the driver lacks", ByDepth, COUNT(ByDepth), FALSE, NULL, TRUE, 1024, 768, 32);
    Firmware.HorizontalResolution = 1024;
    Firmware.VerticalResolution = 768;

    Stored.dmBitsPerPel = 16;
    Check("only a stored depth", ByDepth, COUNT(ByDepth), FALSE, NULL, TRUE, 1024, 768, 16);
    Stored.dmPelsWidth = 1280;
    Stored.dmPelsHeight = 1024;
    Check("stored settings", ByDepth, COUNT(ByDepth), FALSE, NULL, TRUE, 1280, 1024, 16);
    memset(&Stored, 0, sizeof(Stored));

    Request.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_BITSPERPEL;
    Request.dmPelsWidth = 1280;
    Request.dmPelsHeight = 1024;
    Request.dmBitsPerPel = 32;
    Check("a requested mode", ByDepth, COUNT(ByDepth), FALSE, &Request, FALSE, 1280, 1024, 32);

    Check("a WDDM display", ByDepth, COUNT(ByDepth), TRUE, NULL, TRUE, 1920, 1200, 8);
    HasFirmware = FALSE;
    Check("no firmware framebuffer", ByDepth, COUNT(ByDepth), FALSE, NULL, TRUE, 1920, 1200, 8);

    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
source = (options.root / 'subsystems/win/win32k/gdi/eng/ldevobj.c').read_text(errors='replace').replace('\r\n', '\n')
def function(name):
    found = re.search(r'(?ms)^(?:[A-Za-z_][A-Za-z_ *]*\n)+' + name + r'\(.*?^\}\n', source)
    return found.group(0) if found else ''
code = [HEADER] + [function('LDEVOBJ_' + n) for n in ('bGetClosestMode', 'pdmFindExactMode', 'vUseFirmwareMode', 'bProbeAndCaptureDevmode')] + [MAIN]
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
