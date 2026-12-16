# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Realized and animated palettes reach the colors of a 256-color display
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
#define _In_
#define _Inout_
#define _Out_
#define _In_opt_
#define _Out_writes_(x)
#define _Function_class_(x)
#define CONST const
#define APIENTRY
#define NTAPI
#define FASTCALL
#define TRUE 1
#define FALSE 0
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s\n", #x); exit(1); } } while (0)
#define DPRINT1(...) ((void)0)
#define UNIMPLEMENTED ((void)0)
#define RtlZeroMemory(p, n) memset(p, 0, n)
#define RGB(r, g, b) ((uint32_t)(uint8_t)(r) | (uint32_t)(uint8_t)(g) << 8 | (uint32_t)(uint8_t)(b) << 16)
#define GetRValue(c) ((BYTE)(c))
#define GetGValue(c) ((BYTE)((c) >> 8))
#define GetBValue(c) ((BYTE)((c) >> 16))
#define _rotl(v, n) (((v) << ((n) & 31)) | ((v) >> ((32 - (n)) & 31)))
#define InterlockedIncrement(p) (++*(p))
#define CLR_INVALID 0xffffffff
typedef void VOID, *PVOID, *HDC, *HPALETTE, *HSEMAPHORE, *DHPDEV, *HDEV, *HANDLE;
typedef int BOOL;
typedef uint8_t BOOLEAN, BYTE, *PBYTE;
typedef uint16_t USHORT;
typedef int32_t LONG;
typedef uint32_t ULONG, UINT, FLONG, COLORREF, *PULONG;
typedef struct { BYTE peRed, peGreen, peBlue, peFlags; } PALETTEENTRY, *PPALETTEENTRY, *LPPALETTEENTRY;
typedef struct { int Unused; } PALOBJ;
typedef struct { ULONG iUniq; FLONG flXlate; USHORT iSrcType, iDstType; ULONG cEntries; ULONG *pulXlate; } XLATEOBJ;
enum { PAL_INDEXED = 1, PAL_BITFIELDS = 2, PAL_RGB = 4, PAL_BGR = 8, PAL_MONOCHROME = 0x2000, PAL_DIBSECTION = 0x8000, PAL_RGB16_555 = 0x200000, PAL_RGB16_565 = 0x400000 };
enum { PC_RESERVED = 1, PC_EXPLICIT = 2, PC_NOCOLLAPSE = 4, PC_SYS_USED = 0x80 };
enum { SYSPAL_STATIC = 1, SYSPAL_NOSTATIC, SYSPAL_NOSTATIC256 };
enum { NB_RESERVED_COLORS = 20, RC_PALETTE = 0x100, DCTYPE_DIRECT = 0, DCTYPE_MEMORY = 1, DEFAULT_PALETTE = 15, GDITAG_PXLATE = 1 };
enum { XO_TRIVIAL = 1, XO_TABLE = 2, XO_TO_MONO = 4, ERROR_INVALID_HANDLE = 6, ERROR_INVALID_PARAMETER = 87 };
typedef struct { FLONG flFlags; ULONG NumColors, RedMask, GreenMask, BlueMask, ulRedShift, ulGreenShift, ulBlueShift, ulTime; PALETTEENTRY *IndexedColors; PALETTEENTRY Colors[256]; } PALETTE, *PPALETTE;
typedef struct { PPALETTE ppal; } SURFACE, *PSURFACE;
typedef struct
{
    HSEMAPHORE hsemDevLock;
    DHPDEV dhpdev;
    struct { FLONG flRaster; ULONG ulNumPalReg; } gdiinfo;
    struct { BOOL (*SetPalette)(DHPDEV, PALOBJ *, FLONG, ULONG, ULONG); } DriverFunctions;
    PSURFACE pSurface;
    HPALETTE hpalRealized;
    BYTE ajRealizedMap[256];
} PDEVOBJ, *PPDEVOBJ;
typedef struct { int dctype; PPDEVOBJ ppdev; struct { PSURFACE pSurface; PPALETTE ppal; HPALETTE hpal; } dclevel; } DC, *PDC;

static PDEVOBJ Device;
static SURFACE Screen;
static PALETTE ScreenPalette, Logical, Other, *gppalDefault = &Other;
static PALETTE gpalRGB = { PAL_RGB, 0, 0xff, 0xff00, 0xff0000 };
static DC TheDC;
static int Locked, Sets, NearestCalls, Live;
static ULONG First, Count;
static PALETTEENTRY Clut[256];
static void EngAcquireSemaphore(HSEMAPHORE h) { ASSERT(!Locked); Locked++; }
static void EngReleaseSemaphore(HSEMAPHORE h) { ASSERT(Locked == 1); Locked--; }
static BOOL EngIsSemaphoreOwnedByCurrentThread(HSEMAPHORE h) { return Locked; }
static void EngSetLastError(ULONG e) { }
static void *EngAllocMem(int f, size_t n, int t) { Live++; return calloc(1, n); }
static void EngFreeMem(void *p) { Live--; free(p); }
static PDC DC_LockDc(HDC h) { return h; }
static void DC_UnlockDc(PDC p) { ASSERT(!Locked); }
static PPALETTE PALETTE_ShareLockPalette(HPALETTE h) { return h; }
static void PALETTE_ShareUnlockPalette(PPALETTE p) { }
static HPALETTE NtGdiGetStockObject(int i) { return &Other; }
static PPDEVOBJ EngpGetPDEV(void *Name) { return &Device; }
static void PDEVOBJ_vRelease(PPDEVOBJ p) { ASSERT(!Locked); }
static BOOL SetPalette(DHPDEV d, PALOBJ *p, FLONG fl, ULONG iStart, ULONG cColors)
{
    ASSERT(Locked && d == (DHPDEV)0x5eed && iStart + cColors <= 256);
    Sets++; First = iStart; Count = cColors;
    memcpy(Clut + iStart, ((PPALETTE)p)->IndexedColors + iStart, cColors * sizeof(*Clut));
    return TRUE;
}
static ULONG CalculateShift(ULONG a, ULONG b) { return (__builtin_clz(a) - __builtin_clz(b)) & 31; }
static int BitScanForward(ULONG *i, ULONG m) { if (!m) return 0; *i = __builtin_ctz(m); return 1; }
static ULONG PALETTE_ulGetRGBColorFromIndex(PPALETTE p, ULONG i) { return i < p->NumColors ? RGB(p->IndexedColors[i].peRed, p->IndexedColors[i].peGreen, p->IndexedColors[i].peBlue) : 0; }
static ULONG PALETTE_ulGetNearestPaletteIndex(PPALETTE ppal, ULONG iColor);
static ULONG PALETTE_ulGetNearestIndex(PPALETTE p, ULONG c) { return p->flFlags & PAL_INDEXED ? PALETTE_ulGetNearestPaletteIndex(p, c) : c; }
static ULONG PALETTE_ulGetNearestBitFieldsIndex(PPALETTE p, ULONG c) { return c; }
static VOID PALETTE_vGetBitMasks(PPALETTE p, PULONG m) { m[0] = 0xff; m[1] = 0xff00; m[2] = 0xff0000; }
static COLORREF PALETTE_crResolveColor(PPALETTE a, PPALETTE b, COLORREF c) { return c & 0xffffff; }
'''

XLATE_TYPES = r'''
typedef struct _EXLATEOBJ *PEXLATEOBJ;
typedef ULONG (*PFN_XLATE)(PEXLATEOBJ, ULONG);
typedef struct _EXLATEOBJ { XLATEOBJ xlo; PFN_XLATE pfnXlate; PPALETTE ppalSrc, ppalDst, ppalDstDc; HANDLE hColorTransform; ULONG ulRedMask, ulGreenMask, ulBlueMask, ulRedShift, ulGreenShift, ulBlueShift; ULONG aulXlate[6]; } EXLATEOBJ;
static ULONG giUniqueXlate;
'''

MAIN = r'''
static int Cases, Failures;
static void Check(const char *Name, int Good)
{
    Cases++;
    if (!Good) { Failures++; printf("FAIL %s\n", Name); }
}
static PALETTEENTRY Entry(int i, BYTE Flags) { PALETTEENTRY e = { i * 7 + 3, i * 13 + 5, i, Flags }; return e; }
static int Same(PALETTEENTRY a, PALETTEENTRY b) { return a.peRed == b.peRed && a.peGreen == b.peGreen && a.peBlue == b.peBlue; }
static void Init(PALETTE *p, int n, BYTE Flags)
{
    memset(p, 0, sizeof(*p));
    p->flFlags = PAL_INDEXED;
    p->NumColors = n;
    p->IndexedColors = p->Colors;
    for (int i = 0; i < n; i++) p->Colors[i] = Entry(i, Flags);
}
static void Reset(UINT Usage, int n, BYTE Flags)
{
    Init(&ScreenPalette, 256, 0);
    for (int i = 0; i < 256; i++) { PALETTEENTRY e = { i, i, i, 0 }; ScreenPalette.Colors[i] = e; }
    memcpy(Clut, ScreenPalette.Colors, sizeof(Clut));
    Init(&Logical, n, Flags);
    Init(&Other, 256, PC_RESERVED);
    memset(&Device, 0, sizeof(Device));
    Device.dhpdev = (DHPDEV)0x5eed;
    Device.gdiinfo.flRaster = RC_PALETTE;
    Device.DriverFunctions.SetPalette = SetPalette;
    Device.pSurface = &Screen;
    Screen.ppal = &ScreenPalette;
    TheDC.dctype = DCTYPE_DIRECT;
    TheDC.ppdev = &Device;
    TheDC.dclevel.pSurface = &Screen;
    TheDC.dclevel.ppal = &Logical;
    TheDC.dclevel.hpal = &Logical;
    SystemPaletteUse = Usage;
    Sets = First = Count = 0;
}
int main(void)
{
    PALETTEENTRY e[256], Got[256];
    EXLATEOBJ x;
    ULONG Time;
    int i, Good;

    Check("the system colors are kept by default", SystemPaletteUse == SYSPAL_STATIC);

    Reset(SYSPAL_NOSTATIC256, 256, PC_RESERVED);
    Check("a full palette changes every color", IntGdiRealizePalette(&TheDC) == 256);
    for (Good = 1, i = 0; i < 256; i++) Good &= Same(Clut[i], Entry(i, 0));
    Check("a full palette reaches the device at its own indices", Sets == 1 && Good);
    Check("brushes see a new surface palette", ScreenPalette.ulTime == 1);
    Check("realizing again changes nothing", IntGdiRealizePalette(&TheDC) == 0 && Sets == 1);

    memset(Got, 0xff, sizeof(Got));
    Good = IntGetSystemPaletteEntries(&TheDC, 200, 100, Got) == 56;
    for (i = 0; i < 56; i++) Good &= Same(Got[i], Entry(200 + i, 0));
    Check("the system palette is the one of the device", Good);

    for (i = 0; i < 4; i++) e[i] = Entry(100 + i, PC_RESERVED);
    Time = ScreenPalette.ulTime;
    IntAnimatePalette(&Logical, 20, 4, e);
    Good = Sets == 2 && First == 20 && Count == 4 && ScreenPalette.ulTime != Time;
    for (i = 0; i < 4; i++) Good &= Same(Clut[20 + i], e[i]);
    Check("animation updates only its colors", Good && Same(Clut[19], Entry(19, 0)) && Same(Clut[24], Entry(24, 0)));
    IntAnimatePalette(&Logical, 20, 4, e);
    Check("animation to the same colors does not touch the device", Sets == 2);
    Init(&Other, 256, PC_RESERVED);
    { PALETTE Third; Init(&Third, 256, PC_RESERVED); IntAnimatePalette(&Third, 20, 4, Got); }
    Check("a palette that is not realized does not animate the device", Sets == 2);

    Reset(SYSPAL_STATIC, 256, PC_NOCOLLAPSE);
    IntGdiRealizePalette(&TheDC);
    Good = Sets == 1;
    for (i = 0; i < 10; i++) Good &= Same(Clut[i], g_sysPalTemplate[i]) && Same(Clut[246 + i], g_sysPalTemplate[10 + i]);
    Check("the 20 system colors stay", Good);
    Check("the other colors follow them", Same(Clut[10], Entry(0, 0)) && Same(Clut[245], Entry(235, 0)));

    Reset(SYSPAL_STATIC, 3, 0);
    Logical.Colors[0] = g_sysPalTemplate[19];
    Logical.Colors[0].peFlags = 0;
    Logical.Colors[2] = Logical.Colors[1];
    IntGdiRealizePalette(&TheDC);
    Check("equal colors share an entry", Same(Clut[10], Entry(1, 0)) && Clut[11].peRed == 11);

    Reset(SYSPAL_STATIC, 256, 0);
    Device.gdiinfo.flRaster = 0;
    Check("a display without a palette is left alone", IntGdiRealizePalette(&TheDC) == 0 && Sets == 0);
    Reset(SYSPAL_STATIC, 256, 0);
    TheDC.dctype = DCTYPE_MEMORY;
    Check("a memory DC does not change the device", IntGdiRealizePalette(&TheDC) == 0 && Sets == 0);

    Init(&Logical, 256, 0);
    Init(&Other, 256, PC_RESERVED);
    Logical.Colors[9] = Logical.Colors[5]; Other.Colors[9] = Other.Colors[5];
    NearestCalls = 0;
    EXLATEOBJ_vInitialize(&x, &Logical, &Other, 0, 0, 0);
    Check("equal palettes need no translation", (x.xlo.flXlate & XO_TRIVIAL) && NearestCalls == 0 && Live == 0);
    Other.Colors[200].peRed ^= 0x40;
    EXLATEOBJ_vInitialize(&x, &Logical, &Other, 0, 0, 0);
    Check("other palettes are translated", !(x.xlo.flXlate & XO_TRIVIAL) && NearestCalls == 256 && x.xlo.pulXlate[9] == 5);

    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
folder = options.root / 'subsystems/win/win32k/gdi'
palette = (folder / 'ntgdi/palette.c').read_text(errors='replace').replace('\r\n', '\n')
xlate = (folder / 'eng/xlateobj.c').read_text(errors='replace').replace('\r\n', '\n')
def function(source, name):
    found = re.search(r'(?m)^(?:[A-Za-z_][A-Za-z_ ]*\n)*(?:[A-Za-z_][A-Za-z_ ]*[ \n])' + name + r'\([^;{]*?\)\n\{.*?^\}\n', source, re.S)
    return found.group(0) if found else ''
nearest = function(palette, 'PALETTE_ulGetNearestPaletteIndex').replace('ULONG\nNTAPI', 'static ULONG', 1).replace('{\n', '{\n    NearestCalls++;\n', 1)
initialize = function(xlate, 'EXLATEOBJ_vInitialize')
callbacks = sorted(set(re.findall(r'EXLATEOBJ_iXlate\w+', initialize)))
code = [HEADER,
        re.search(r'(?m)^static UINT SystemPaletteUse = .*?$', palette).group(0),
        re.search(r'(?ms)^const PALETTEENTRY g_sysPalTemplate.*?^\};\n', palette).group(0),
        nearest]
code += [function(palette, n) for n in ('PALETTE_bSetSlot', 'PALETTE_cMapToSurface', 'PALETTE_ppalManaged', 'IntGdiRealizePalette',
                                        'PALETTE_vAnimateDevice', 'IntAnimatePalette', 'IntGetSystemPaletteEntries')]
code += [XLATE_TYPES] + ['static ULONG %s(PEXLATEOBJ p, ULONG c) { return c + %d; }' % (n, i) for i, n in enumerate(callbacks)]
code += ['static void EXLATEOBJ_vInitRGBToMono(PEXLATEOBJ p, ULONG a, ULONG b, BOOL c) { }',
         'static BOOL XlateNeedsFieldExpansion(PPALETTE a, PPALETTE b) { return FALSE; }',
         function(xlate, 'EXLATEOBJ_iDstColorIndex'), function(xlate, 'XlateHasSameColors'), initialize, MAIN]
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
