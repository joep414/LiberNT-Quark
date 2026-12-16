# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     DirectDraw puts the palette of a primary surface in the display's palette
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define WINAPI
#define TRUE 1
#define FALSE 0
#define TRACE(...) ((void)0)
#define SUCCEEDED(h) ((h) >= 0)
#define FAILED(h) ((h) < 0)
#define CHECK(x) do { if (!(x)) { printf("FAIL assertion %s\n", #x); exit(1); } } while (0)
typedef int BOOL, HRESULT;
typedef uint16_t WORD;
typedef uint32_t DWORD, UINT;
typedef void *HDC, *HPALETTE, *HGDIOBJ;
typedef struct { uint8_t peRed, peGreen, peBlue, peFlags; } PALETTEENTRY;
typedef struct { WORD palVersion, palNumEntries; PALETTEENTRY palPalEntry[1]; } LOGPALETTE;
typedef struct { int Unused; } IDirectDrawPalette;
enum { DD_OK = 0, DDERR_INVALIDPARAMS = -1, DDPCAPS_1BIT = 0x100, DDPCAPS_2BIT = 0x200, DDPCAPS_4BIT = 1, DDPCAPS_8BIT = 4, DDPCAPS_PRIMARYSURFACE = 0x10 };
enum { DDSCL_EXCLUSIVE = 0x10, DDSCL_NORMAL = 8, DDRAW_DEVICE_STATE_OK = 0, DDRAW_DEVICE_STATE_LOST = 1 };
enum { RASTERCAPS = 38, RC_PALETTE = 0x100, PC_RESERVED = 1, PC_EXPLICIT = 2, SYSPAL_ERROR = 0, SYSPAL_STATIC = 1, SYSPAL_NOSTATIC256 = 3, DEFAULT_PALETTE = 15 };
struct wined3d_palette { PALETTEENTRY colors[256]; };
struct ddraw;
struct ddraw_surface { int Unused; };
struct ddraw_palette { struct wined3d_palette *wined3d_palette; struct ddraw *ddraw; DWORD flags; };
struct ddraw { DWORD cooperative_level; int device_state; struct ddraw_surface *primary; HPALETTE gdi_palette; };
static int Redraws, Palettes, Dcs, Realizes, Usage = SYSPAL_STATIC, Managed = 1;
static PALETTEENTRY Screen[256], Colors[256];
static HPALETTE Default = (HPALETTE)0x10, Own = (HPALETTE)0x20, Selected = (HPALETTE)0x10, Realized;
static HDC GetDC(void *w) { Dcs++; return (HDC)1; }
static int ReleaseDC(void *w, HDC h) { CHECK(Selected == Default); Dcs--; return 1; }
static int GetDeviceCaps(HDC h, int i) { return Managed ? RC_PALETTE : 0; }
static UINT SetSystemPaletteUse(HDC h, UINT u) { UINT o = Usage; Usage = u; return o; }
static UINT GetSystemPaletteUse(HDC h) { return Usage; }
static int Foreground = 1;
static DWORD GetCurrentProcessId(void) { return 7; }
static void *GetForegroundWindow(void) { return (void *)1; }
static DWORD GetWindowThreadProcessId(void *w, DWORD *p) { *p = Foreground ? 7 : 8; return 1; }
static HGDIOBJ GetStockObject(int i) { return Default; }
static HPALETTE SelectPalette(HDC h, HPALETTE p, BOOL b) { HPALETTE o = Selected; Selected = p; return o; }
static HPALETTE CreatePalette(const LOGPALETTE *p) { CHECK(!Palettes && p->palVersion == 0x300 && p->palNumEntries == 256); Palettes++; memcpy(Colors, p->palPalEntry, sizeof(Colors)); return Own; }
static BOOL DeleteObject(HGDIOBJ p) { CHECK(p == Own && Selected != Own); Palettes--; return TRUE; }
static UINT RealizePalette(HDC h)
{
    Realizes++; Realized = Selected;
    memset(Screen, 0, sizeof(Screen));
    for (int i = 0; i < 256; i++)
    {
        int Static = Usage == SYSPAL_STATIC && (i < 10 || i >= 246);
        if (Selected != Own) continue;
        CHECK(Static ? Colors[i].peFlags == PC_EXPLICIT && Colors[i].peRed == i : Colors[i].peFlags == PC_RESERVED);
        if (!Static) Screen[i] = Colors[i];
    }
    return 1;
}
static BOOL AnimatePalette(HPALETTE p, UINT s, UINT n, const PALETTEENTRY *e)
{
    CHECK(p == Own && s + n <= 256);
    for (UINT i = 0; i < n; i++) if (Colors[s + i].peFlags & PC_RESERVED) { Colors[s + i] = e[i]; if (Realized == Own) Screen[s + i] = e[i]; }
    return TRUE;
}
static UINT GetSystemPaletteEntries(HDC h, UINT s, UINT n, PALETTEENTRY *e) { memcpy(e, Screen + s, n * sizeof(*e)); return n; }
static void wined3d_mutex_lock(void) { }
static void wined3d_mutex_unlock(void) { }
static BOOL wined3d_bound_range(UINT s, UINT n, UINT m) { return s <= m && n <= m - s; }
static HRESULT wined3d_palette_set_entries(struct wined3d_palette *p, DWORD f, UINT s, UINT n, const PALETTEENTRY *e) { memcpy(p->colors + s, e, n * sizeof(*e)); return 0; }
static HRESULT wined3d_palette_get_entries(struct wined3d_palette *p, DWORD f, UINT s, UINT n, PALETTEENTRY *e) { memcpy(e, p->colors + s, n * sizeof(*e)); return 0; }
static HRESULT ddraw_surface_update_frontbuffer(struct ddraw_surface *s, void *r, BOOL b, UINT i) { Redraws++; return 0; }
static struct ddraw_palette *impl_from_IDirectDrawPalette(IDirectDrawPalette *p) { return (struct ddraw_palette *)p; }
static unsigned int palette_size(DWORD flags);
'''

MAIN = r'''
static int Cases, Failures;
static void Check(const char *Name, int Good) { Cases++; if (!Good) { Failures++; printf("FAIL %s\n", Name); } }
static struct wined3d_palette Entries;
static struct ddraw_surface Primary;
static struct ddraw Dd = { DDSCL_EXCLUSIVE, DDRAW_DEVICE_STATE_OK, &Primary };
static struct ddraw_palette Palette = { &Entries, &Dd, DDPCAPS_8BIT | DDPCAPS_PRIMARYSURFACE };
static int Set(int First, int Count, int Seed)
{
    PALETTEENTRY e[256];
    for (int i = 0; i < Count; i++) { PALETTEENTRY v = { Seed + i, Seed * 3 + i, i, 0 }; e[i] = v; }
    Redraws = 0;
    return ddraw_palette_SetEntries((IDirectDrawPalette *)&Palette, 0, First, Count, e);
}
static int ShownRange(int First, int End)
{
    for (int i = First; i < End; i++) if (Screen[i].peRed != Entries.colors[i].peRed || Screen[i].peGreen != Entries.colors[i].peGreen || Screen[i].peBlue != Entries.colors[i].peBlue) return 0;
    return 1;
}
static int Shown(void) { return ShownRange(0, 256); }
int main(void)
{
    Set(0, 256, 9);
    Check("the first palette reaches the display and redraws once", Shown() && Redraws == 1);
    Set(230, 15, 77);
    Check("cycling colors changes the display without a redraw", Shown() && Redraws == 0);
    Realized = Default; memset(Screen, 0x55, sizeof(Screen));
    Set(230, 15, 33);
    Check("a palette lost to a mode switch is realized again", Shown() && Redraws == 1 && Palettes == 1);
    Dd.device_state = DDRAW_DEVICE_STATE_LOST;
    Set(230, 15, 44);
    Check("in the background the display palette is given back", !Dd.gdi_palette && !Palettes && Usage == SYSPAL_STATIC && Realized == Default);
    Dd.device_state = DDRAW_DEVICE_STATE_OK;
    Dd.cooperative_level = DDSCL_NORMAL;
    Set(0, 256, 5);
    Check("a windowed application changes all but the system colors", ShownRange(10, 246) && !ShownRange(0, 10) && !ShownRange(246, 256) && Redraws == 1 && Usage == SYSPAL_STATIC);
    Set(230, 20, 12);
    Check("its colors cycle without a redraw", ShownRange(10, 246) && !Redraws);
    Realized = Default; memset(Screen, 0x55, sizeof(Screen)); Foreground = 0; Realizes = 0;
    Set(230, 15, 34);
    Check("in the background it leaves the palette of the active application", !Realizes && Screen[100].peRed == 0x55 && Palettes == 1 && Redraws == 1);
    Foreground = 1;
    Set(230, 15, 35);
    Check("in the foreground it takes its colors back", ShownRange(10, 246) && Redraws == 1 && Palettes == 1);
    Check("a windowed application can put palette-indexed surfaces on the display", ddraw_can_realize_palette());
    Dd.cooperative_level = DDSCL_EXCLUSIVE;
    ddraw_realize_palette(&Dd, &Palette);
    Check("going full-screen takes the system colors too", Shown() && Usage == SYSPAL_NOSTATIC256 && Palettes == 1);
    Dd.cooperative_level = DDSCL_NORMAL;
    ddraw_realize_palette(&Dd, &Palette);
    Check("leaving it gives them back", ShownRange(10, 246) && !ShownRange(0, 10) && Usage == SYSPAL_STATIC && Palettes == 1);
    Dd.device_state = DDRAW_DEVICE_STATE_LOST; ddraw_realize_palette(&Dd, &Palette); Dd.device_state = DDRAW_DEVICE_STATE_OK;
    Dd.cooperative_level = DDSCL_EXCLUSIVE;
    Check("a full-screen application can", ddraw_can_realize_palette());
    Managed = 0;
    Check("not on a display without a palette", !ddraw_can_realize_palette());
    Managed = 0; Realizes = 0;
    Set(0, 256, 6);
    Check("a display without a palette is redrawn", Redraws == 1 && !Realizes && !Palettes);
    Check("no DC is lost", !Dcs);
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
text = (options.root / 'dll/directx/wine/ddraw/palette.c').read_text(errors='replace').replace('\r\n', '\n')
def function(name):
    found = re.search(r'(?m)^[A-Za-z_][A-Za-z_ ]*\b' + name + r'\([^;{]*?\)\n\{.*?^\}\n', text, re.S)
    return found.group(0) if found else ''
code = [HEADER] + [function(n) for n in ('ddraw_is_foreground', 'palette_size', 'ddraw_screen_has_colours', 'ddraw_release_gdi_palette', 'ddraw_can_realize_palette', 'ddraw_realize_palette', 'ddraw_palette_SetEntries')] + [MAIN]
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
