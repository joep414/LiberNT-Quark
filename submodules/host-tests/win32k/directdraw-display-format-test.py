# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     DirectDraw asks for and reports the pixel format the display driver scans out
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define __REACTOS__ 1
#define WINAPI
#define CDECL
#define TRUE 1
#define FALSE 0
#define TRACE(...) ((void)0)
#define WARN(...) ((void)0)
#define ERR(...) ((void)0)
#define TRACE_ON(x) 0
#define SUCCEEDED(h) ((h) >= 0)
#define FAILED(h) ((h) < 0)
typedef int BOOL, HRESULT;
typedef uint16_t WCHAR;
typedef uint32_t DWORD, UINT;
typedef int32_t LONG;

enum { DD_OK = 0, WINED3D_OK = 0, DDERR_INVALIDPARAMS = -1, WINED3DERR_NOTAVAILABLE = -2 };
enum { DDPF_RGB = 0x40, DDPF_PALETTEINDEXED8 = 0x20, DDSD_HEIGHT = 2, DDSD_WIDTH = 4, DDSD_PITCH = 8, DDSD_PIXELFORMAT = 0x1000, DDSD_REFRESHRATE = 0x40000 };
enum { DM_BITSPERPEL = 0x40000, DM_PELSWIDTH = 0x80000, DM_PELSHEIGHT = 0x100000, DM_DISPLAYFLAGS = 0x200000, DM_DISPLAYFREQUENCY = 0x400000, DM_INTERLACED = 2 };
enum { CDS_TEST = 2, CDS_FULLSCREEN = 4, DISP_CHANGE_SUCCESSFUL = 0, DISP_CHANGE_BADMODE = -2, ENUM_CURRENT_SETTINGS = -1, WINED3D_BIND_RENDER_TARGET = 1 };
enum { DDSCL_EXCLUSIVE = 0x10 };
enum wined3d_format_id { WINED3DFMT_UNKNOWN, WINED3DFMT_P8_UINT, WINED3DFMT_B5G5R5X1_UNORM, WINED3DFMT_B5G6R5_UNORM, WINED3DFMT_B8G8R8_UNORM, WINED3DFMT_B8G8R8X8_UNORM };
enum { WINED3D_SCANLINE_ORDERING_UNKNOWN, WINED3D_SCANLINE_ORDERING_PROGRESSIVE, WINED3D_SCANLINE_ORDERING_INTERLACED };
typedef struct { DWORD dwSize, dwFlags, dwRGBBitCount, dwRBitMask, dwGBitMask, dwBBitMask; } DDPIXELFORMAT;
typedef struct { DWORD dwSize, dwFlags, dwHeight, dwWidth; LONG lPitch; DWORD dwRefreshRate; DDPIXELFORMAT ddpfPixelFormat; } DDSURFACEDESC, DDSURFACEDESC2;
typedef struct { DWORD dmSize, dmFields, dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFrequency, dmDisplayFlags; } DEVMODEW;
typedef struct { int Unused; } IDirectDraw7;
struct wined3d_format { enum wined3d_format_id id; UINT byte_count; };
struct wined3d_output { void *adapter; const WCHAR *device_name; enum wined3d_format_id screen_format; };
struct wined3d_display_mode { UINT width, height, refresh_rate; enum wined3d_format_id format_id; int scanline_ordering; };
struct ddraw_hal { BOOL usable; DDPIXELFORMAT format; };
typedef struct { LONG left, top, right, bottom; } RECT;
enum { DDERR_NOEXCLUSIVEMODE = -3, WINED3D_MULTISAMPLE_NONE = 0, DDRAW_RESTORE_MODE = 1, DDRAW_DEVICE_STATE_OK = 0, DDRAW_DEVICE_STATE_NOT_RESTORED = 2 };
struct ddraw_surface { DDSURFACEDESC2 surface_desc; };
struct ddraw { struct wined3d_output *wined3d_output; struct ddraw_hal *hal; DWORD cooperative_level; struct ddraw_surface *primary; void *wined3d_swapchain; DWORD flags; LONG device_state; };
static struct ddraw *exclusive_ddraw;
static DWORD force_refresh_rate;
static enum wined3d_format_id Resized;
static void SetRect(RECT *r, int a, int b, int c, int d) { }
static void ClipCursor(const RECT *r) { }
static LONG InterlockedCompareExchange(LONG *p, LONG n, LONG o) { LONG v = *p; if (v == o) *p = n; return v; }
static HRESULT hr_ddraw_from_wined3d(HRESULT hr) { return hr; }
static HRESULT wined3d_swapchain_resize_buffers(void *s, UINT n, UINT w, UINT h, enum wined3d_format_id f, int t, UINT q, UINT g) { Resized = f; return 0; }
static struct wined3d_display_mode Mode;
static DDPIXELFORMAT Scanned;
static int HalWorks, Tests, Changes;
static DWORD Supported, Current, CurrentRate;
static void wined3d_mutex_lock(void) { }
static void DDRAW_dump_surface_desc(void *p) { }
static void wined3d_mutex_unlock(void) { }
static struct ddraw *impl_from_IDirectDraw7(IDirectDraw7 *p) { return (struct ddraw *)p; }
static HRESULT wined3d_output_get_display_mode(struct wined3d_output *o, struct wined3d_display_mode *m, void *r) { *m = Mode; if (o->screen_format) m->format_id = o->screen_format; return 0; }
static BOOL ddraw_hal_refresh(struct ddraw_hal *h) { if (HalWorks) h->format = Scanned; return h->usable = HalWorks; }
static const DDPIXELFORMAT Formats[] =
{
    { 24 }, { 24, DDPF_RGB | DDPF_PALETTEINDEXED8, 8 }, { 24, DDPF_RGB, 16, 0x7c00, 0x3e0, 0x1f }, { 24, DDPF_RGB, 16, 0xf800, 0x7e0, 0x1f },
    { 24, DDPF_RGB, 24, 0xff0000, 0xff00, 0xff }, { 24, DDPF_RGB, 32, 0xff0000, 0xff00, 0xff },
};
static void ddrawformat_from_wined3dformat(DDPIXELFORMAT *p, enum wined3d_format_id id) { *p = Formats[id]; }
static enum wined3d_format_id wined3dformat_from_ddrawformat(const DDPIXELFORMAT *p)
{
    for (int i = 1; i < 6; i++) if (p->dwRGBBitCount == Formats[i].dwRGBBitCount && p->dwRBitMask == Formats[i].dwRBitMask) return i;
    return WINED3DFMT_UNKNOWN;
}
static const struct wined3d_format *wined3d_get_format(void *a, enum wined3d_format_id id, int b)
{
    static struct wined3d_format f;
    f.id = id; f.byte_count = Formats[id].dwRGBBitCount / 8;
    return &f;
}
static BOOL EnumDisplaySettingsW(const WCHAR *n, int i, DEVMODEW *m) { m->dmFields = DM_BITSPERPEL | DM_PELSWIDTH | DM_PELSHEIGHT; m->dmBitsPerPel = Current; m->dmPelsWidth = 640; m->dmPelsHeight = 480; return TRUE; }
static LONG ChangeDisplaySettingsExW(const WCHAR *n, DEVMODEW *m, void *w, DWORD f, void *p)
{
    int Good = m->dmBitsPerPel < 33 && (Supported >> (m->dmBitsPerPel - 1) & 1);
    if (f & CDS_TEST) { Tests++; return Good ? DISP_CHANGE_SUCCESSFUL : DISP_CHANGE_BADMODE; }
    if (!Good) return DISP_CHANGE_BADMODE;
    Changes++; Current = m->dmBitsPerPel; CurrentRate = m->dmFields & DM_DISPLAYFREQUENCY ? m->dmDisplayFrequency : 0;
    return DISP_CHANGE_SUCCESSFUL;
}
#define DEPTH(n) (1u << ((n) - 1))
'''

MAIN = r'''
static int Cases, Failures;
static void Check(const char *Name, int Good) { Cases++; if (!Good) { Failures++; printf("FAIL %s\n", Name); } }
static struct ddraw_hal Hal;
static struct wined3d_output Output;
static struct ddraw Dd = { &Output, &Hal, DDSCL_EXCLUSIVE };
static int Reported(enum wined3d_format_id Known, enum wined3d_format_id Shown, enum wined3d_format_id Want)
{
    DDSURFACEDESC2 d = { sizeof(d) };
    Mode = (struct wined3d_display_mode){ 800, 600, 60, Known };
    Scanned = Formats[Shown];
    return ddraw7_GetDisplayMode((IDirectDraw7 *)&Dd, &d) == DD_OK && !memcmp(&d.ddpfPixelFormat, &Formats[Want], sizeof(d.ddpfPixelFormat))
        && d.lPitch == (LONG)(800 * Formats[Want].dwRGBBitCount / 8);
}
static int Set(enum wined3d_format_id id, DWORD Modes, DWORD Now)
{
    struct wined3d_display_mode m = { 640, 480, 75, id, WINED3D_SCANLINE_ORDERING_UNKNOWN };
    Supported = Modes; Current = Now; Tests = Changes = 0;
    return wined3d_output_set_display_mode(&Output, &m) == WINED3D_OK && Output.screen_format == id;
}
int main(void)
{
    HalWorks = 1;
    Check("a 24 bpp display is reported as 24 bpp", Reported(WINED3DFMT_B8G8R8X8_UNORM, WINED3DFMT_B8G8R8_UNORM, WINED3DFMT_B8G8R8_UNORM));
    Check("a 16 bpp mode with 5-5-5 colors is reported as such", Reported(WINED3DFMT_B5G6R5_UNORM, WINED3DFMT_B5G5R5X1_UNORM, WINED3DFMT_B5G5R5X1_UNORM));
    Check("a 16 bpp display keeps its format", Reported(WINED3DFMT_B5G6R5_UNORM, WINED3DFMT_B5G6R5_UNORM, WINED3DFMT_B5G6R5_UNORM));
    Check("a 32 bpp display keeps its format", Reported(WINED3DFMT_B8G8R8X8_UNORM, WINED3DFMT_B8G8R8X8_UNORM, WINED3DFMT_B8G8R8X8_UNORM));
    Check("an 8 bpp display keeps its format", Reported(WINED3DFMT_P8_UINT, WINED3DFMT_P8_UINT, WINED3DFMT_P8_UINT));
    HalWorks = 0;
    Check("a stale driver format is not used", Reported(WINED3DFMT_B8G8R8X8_UNORM, WINED3DFMT_B8G8R8_UNORM, WINED3DFMT_B8G8R8X8_UNORM));
    Dd.hal = NULL;
    Check("a display without a driver HAL keeps its format", Reported(WINED3DFMT_B8G8R8X8_UNORM, WINED3DFMT_B8G8R8_UNORM, WINED3DFMT_B8G8R8X8_UNORM));

    Check("a 15 bpp mode is asked for as 15 bpp", Set(WINED3DFMT_B5G5R5X1_UNORM, DEPTH(15) | DEPTH(16), 32) && Current == 15 && CurrentRate == 75 && Changes == 1);
    Check("a display without 15 bpp gets 16 bpp", Set(WINED3DFMT_B5G5R5X1_UNORM, DEPTH(16), 32) && Current == 16 && Changes == 1);
    Check("a 16 bpp mode is asked for as 16 bpp", Set(WINED3DFMT_B5G6R5_UNORM, DEPTH(15) | DEPTH(16), 32) && Current == 16 && !Tests);
    Check("a mode already set is not set again", Set(WINED3DFMT_B5G5R5X1_UNORM, DEPTH(15) | DEPTH(16), 15) && !Changes);
    Check("8, 24 and 32 bpp are asked for as they are", Set(WINED3DFMT_P8_UINT, ~0u, 16) && Current == 8 && Set(WINED3DFMT_B8G8R8_UNORM, ~0u, 16) && Current == 24 &&
          Set(WINED3DFMT_B8G8R8X8_UNORM, ~0u, 16) && Current == 32 && !Tests);
    {
        struct ddraw_surface Primary = { 0 };
        Dd.hal = &Hal; Dd.primary = &Primary; HalWorks = 1; Supported = DEPTH(16); Current = 32;
        Scanned = Formats[WINED3DFMT_B5G5R5X1_UNORM];
        Check("a primary kept through a mode change has the colors of the driver", ddraw7_SetDisplayMode((IDirectDraw7 *)&Dd, 640, 480, 16, 0, 0) == DD_OK && Current == 16 &&
              Resized == WINED3DFMT_B5G5R5X1_UNORM && Primary.surface_desc.ddpfPixelFormat.dwGBitMask == 0x3e0 && Dd.device_state == DDRAW_DEVICE_STATE_NOT_RESTORED);
        Supported = DEPTH(32); Scanned = Formats[WINED3DFMT_B8G8R8X8_UNORM]; Dd.device_state = 0;
        Check("and the colors asked for when they are the same", ddraw7_SetDisplayMode((IDirectDraw7 *)&Dd, 640, 480, 32, 0, 0) == DD_OK && Resized == WINED3DFMT_B8G8R8X8_UNORM &&
              Primary.surface_desc.ddpfPixelFormat.dwRGBBitCount == 32);
    }
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
def functions(path, names):
    text = (options.root / path).read_text(errors='replace').replace('\r\n', '\n')
    found = [re.search(r'(?m)^[A-Za-z_][A-Za-z_ 0-9]*\b' + name + r'\([^;{]*?\)\n\{.*?^\}\n', text, re.S) for name in names]
    return [match.group(0) for match in found if match]
code = [HEADER] + functions('dll/directx/wine/wined3d/directx.c', ('equal_display_mode', 'wined3d_output_set_display_mode'))
code += functions('dll/directx/wine/ddraw/ddraw.c', ('ddraw_get_display_mode', 'ddraw7_GetDisplayMode', 'ddraw7_SetDisplayMode')) + [MAIN]
code[0] = code[0] + '\n#define dmPosition dmSize\n#define dmDisplayOrientation dmSize\n#define DM_POSITION 0\n#define DM_DISPLAYORIENTATION 0\n'
text = '\n'.join(code)
text = re.sub(r'mode1->dmPosition\.x != mode2->dmPosition\.x\s*\|\| mode1->dmPosition\.y != mode2->dmPosition\.y', '0', text)
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text(text)
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
