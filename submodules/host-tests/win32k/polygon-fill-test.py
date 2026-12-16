#!/usr/bin/env python3
# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Polygons honor the fill mode and the raster operation, and a wide pen outlines them in place
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HEADER = r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#define TRUE 1
#define FALSE 0
#define CONST const
#define APIENTRY
#define FASTCALL
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s line %d\n", #x, __LINE__); exit(1); } } while (0)
#define DPRINT1(...) ((void)0)
#define _PRAGMA_WARNING_SUPPRESS(x)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
typedef int BOOL, INT;
typedef unsigned char BYTE;
typedef int32_t LONG;
typedef uint32_t ULONG, FLONG, ROP4, MIX, COLORREF;
typedef void *PVOID, *HPATH;
typedef struct { LONG left, top, right, bottom; } RECTL;
typedef struct { LONG x, y; } POINTL, POINT, *PPOINT, *LPPOINT;
typedef struct { int Unused; } SURFOBJ, CLIPOBJ, BRUSHOBJ;
typedef struct { SURFOBJ SurfObj; } SURFACE;
typedef struct { FLONG flAttrs; BOOL bWide; } BRUSH, *PBRUSH;
typedef struct { BRUSHOBJ BrushObject; } EBRUSHOBJ;
typedef struct { struct { HPATH hHmgr; } BaseObject; int state, newStroke, numEntriesUsed; POINT pos; POINT pPoints[64]; BYTE pFlags[64]; } PATH, *PPATH;
typedef struct { BYTE jFillMode, jROP2; FLONG ulDirty_; COLORREF crBackgroundClr; } DC_ATTR, *PDC_ATTR;
typedef struct { CLIPOBJ co; PDC_ATTR pdcattr; struct { SURFACE *pSurface; PBRUSH pbrFill, pbrLine; HPATH hPath; FLONG flPath; } dclevel; POINTL ptlDCOrig, ptlFillOrigin; EBRUSHOBJ eboFill, eboLine; } DC, *PDC;
typedef struct { const POINT *ppt; int cpt; } ENGPATH;
typedef enum { EngpDriverDrawNotHandled, EngpDriverDrawDone, EngpDriverDrawFailed } ENGP_DRIVER_DRAW;
enum { ALTERNATE = 1, WINDING = 2, FP_ALTERNATEMODE = 1, FP_WINDINGMODE = 2 };
enum { R2_COPYPEN = 13, R2_XORPEN = 7, R3_OPINDEX_PATCOPY = 0xF0 };
enum { DIRTY_FILL = 1, DC_BRUSH_DIRTY = 2, DIRTY_LINE = 4, DC_PEN_DIRTY = 8, BR_IS_NULL = 0x100, DCPATH_ACTIVE = 1 };
enum { PT_CLOSEFIGURE = 1, PT_LINETO = 2, PT_MOVETO = 6, PATH_Closed = 2, FL_ZERO_MEMORY = 1, ERROR_INVALID_PARAMETER = 87 };
#define FIXUP_ROP2(rop2) ((((rop2) - 1) & 0xF) + 1)
#define ROP2_TO_MIX(x) (((x) << 8) | (x))
#define ROP4_FROM_INDEX(x) ((x) | ((x) << 8))
#define MIX_TO_ROP4(mix) ((mix) == 0x0D0D ? 0xF0F0 : (mix) == 0x0707 ? 0x5A5A : 0xDEAD)
#define IntIsEffectiveWidePen(b) ((b)->bWide)

enum { W = 64, H = 64 };
static int Pixels[H][W], BadRop, Spans, Cases, Failures, Allocations, Scale = 1, FailPath;
static ROP4 WantRop;
static char Log[4096];
static PVOID EngAllocMem(ULONG f, size_t n, ULONG tag) { Allocations++; return calloc(1, n); }
static void EngFreeMem(PVOID p) { Allocations--; free(p); }
static void EngSetLastError(ULONG e) { }
static BOOL IntEngBitBlt(SURFOBJ *d, SURFOBJ *s, SURFOBJ *m, CLIPOBJ *c, PVOID x, RECTL *r, POINTL *a, POINTL *b, BRUSHOBJ *pbo, POINTL *o, ROP4 rop)
{
    LONG px, py;
    Spans++;
    if (rop != WantRop) BadRop++;
    for (py = max(r->top, 0); py < min(r->bottom, H); py++)
        for (px = max(r->left, 0); px < min(r->right, W); px++)
            Pixels[py][px]++;
    return TRUE;
}
static BOOL IntEngLineTo(SURFOBJ *a, CLIPOBJ *b, BRUSHOBJ *c, LONG d, LONG e, LONG f, LONG g, RECTL *h, MIX i) { return TRUE; }
static BOOL IntEngLineToEx(SURFOBJ *a, CLIPOBJ *b, BRUSHOBJ *c, LONG x1, LONG y1, LONG x2, LONG y2, RECTL *h, MIX i, ULONG j, LONG *k)
{
    sprintf(Log + strlen(Log), "line %d,%d-%d,%d;", x1, y1, x2, y2);
    return TRUE;
}
static FLONG DriverModes;
static BOOL EngpDriverFillsPaths(SURFOBJ *s, FLONG fl, BOOL curves) { return (DriverModes & fl) != 0; }
static BOOL ENGPATH_bInit(ENGPATH *p, const POINT *ppt, const BYTE *t, int n, const POINTL *o, BOOL close, BOOL i) { p->ppt = ppt; p->cpt = n; return TRUE; }
static void ENGPATH_vCleanup(ENGPATH *p) { }
static ENGP_DRIVER_DRAW EngpDriverFillPath(SURFOBJ *s, ENGPATH *p, CLIPOBJ *c, BRUSHOBJ *b, POINTL *o, MIX mix, FLONG fl)
{
    sprintf(Log + strlen(Log), "driver fill mode %u mix %x;", fl, mix);
    return EngpDriverDrawDone;
}
static void IntLPtoDP(PDC d, PPOINT p, int n) { while (n--) { p[n].x *= Scale; p[n].y *= Scale; } }
static void DC_vUpdateFillBrush(PDC d) { }
static void DC_vUpdateLineBrush(PDC d) { }
static MIX IntGdiLineMix(PDC d) { return 0x0D0D; }
static ULONG TranslateCOLORREF(PDC d, COLORREF c) { return c; }
static PATH ThePath;
static int PathsAlive;
static char DeletedCaller;
static PPATH PATH_CreatePath(int n) { if (FailPath) return NULL; memset(&ThePath, 0, sizeof(ThePath)); ThePath.BaseObject.hHmgr = &ThePath; ThePath.newStroke = TRUE; PathsAlive++; return &ThePath; }
static BOOL PATH_Delete(HPATH h) { if (h == &ThePath) PathsAlive--; else if (h) DeletedCaller = 1; return TRUE; }
static void PATH_UnlockPath(PPATH p) { }
static BOOL PATH_AddEntry(PPATH p, const POINT *ppt, BYTE f) { p->pPoints[p->numEntriesUsed] = *ppt; p->pFlags[p->numEntriesUsed++] = f; return TRUE; }
static BOOL PATH_MoveTo(PDC d, PPATH p) { return FALSE; }
static BOOL PATH_LineTo(PDC d, INT x, INT y)
{
    POINT pt = { x, y }, Current = { 0, 0 };
    if (ThePath.newStroke) { ThePath.newStroke = FALSE; PATH_AddEntry(&ThePath, &Current, PT_MOVETO); }
    IntLPtoDP(d, &pt, 1);
    return PATH_AddEntry(&ThePath, &pt, PT_LINETO);
}
static BOOL PATH_StrokePath(PDC d, PPATH p)
{
    int i;
    strcat(Log, "stroke");
    for (i = 0; i < p->numEntriesUsed; i++) sprintf(Log + strlen(Log), " %d:%d,%d", p->pFlags[i], p->pPoints[i].x, p->pPoints[i].y);
    strcat(Log, ";");
    return TRUE;
}
static void Expect(const char *Name, int Ok) { Cases++; if (!Ok) { Failures++; printf("FAIL %s\n", Name); } }
static void Check(const char *Name, const char *Want) { Cases++; if (strcmp(Log, Want)) { Failures++; printf("FAIL %s: want [%s] got [%s]\n", Name, Want, Log); } Log[0] = 0; }
'''

MAIN = r'''
static SURFACE Screen;
static BRUSHOBJ Brush;
static POINTL Origin;
static unsigned Seed = 1;
static int Random(int n) { Seed = Seed * 1103515245 + 12345; return (Seed >> 16) % n; }

static void Fill(POINT *apt, int n, BYTE Mode, BYTE Rop)
{
    DC_ATTR Attr = { Mode, Rop };
    DC Dc = { 0 };
    BRUSH Solid = { 0 }, Null = { BR_IS_NULL };
    POINT aptCopy[16];
    memcpy(aptCopy, apt, n * sizeof(*apt));
    Dc.pdcattr = &Attr;
    Dc.dclevel.pSurface = &Screen;
    Dc.dclevel.pbrFill = &Solid;
    Dc.dclevel.pbrLine = &Null;
    memset(Pixels, 0, sizeof(Pixels));
    BadRop = Spans = 0;
    WantRop = Rop == R2_XORPEN ? 0x5A5A : 0xF0F0;
    Expect("the polygon is filled", IntGdiPolygon(&Dc, aptCopy, n));
}
static int Covers(int x1, int y1, int x2, int y2, int Want)
{
    int x, y;
    for (y = y1; y < y2; y++) for (x = x1; x < x2; x++) if (Pixels[y][x] != Want) return 0;
    return 1;
}
static void TestNested(void)
{
    /* An outer and an inner square joined by a bridge, wound alike and then in opposite directions */
    POINT Same[] = { { 10, 10 }, { 50, 10 }, { 50, 50 }, { 10, 50 }, { 10, 10 }, { 20, 20 }, { 40, 20 }, { 40, 40 }, { 20, 40 }, { 20, 20 } };
    POINT Opposite[] = { { 10, 10 }, { 50, 10 }, { 50, 50 }, { 10, 50 }, { 10, 10 }, { 20, 20 }, { 20, 40 }, { 40, 40 }, { 40, 20 }, { 20, 20 } };
    Fill(Same, 10, WINDING, R2_COPYPEN);
    Expect("winding fills a figure wound twice", Covers(21, 21, 39, 39, 1) && Covers(11, 22, 19, 38, 1) && Covers(42, 11, 49, 49, 1));
    Expect("winding leaves the outside alone", Covers(0, 0, W, 10, 0) && Covers(52, 0, W, H, 0));
    Fill(Same, 10, ALTERNATE, R2_COPYPEN);
    Expect("alternate leaves a figure wound twice empty", Covers(22, 21, 39, 39, 0) && Covers(11, 22, 19, 38, 1));
    Fill(Opposite, 10, WINDING, R2_COPYPEN);
    Expect("winding leaves a hole wound the other way", Covers(22, 21, 39, 39, 0) && Covers(11, 22, 19, 38, 1));
    Expect("fills use the copy raster operation", BadRop == 0);
    Expect("no edges are left", Allocations == 0);
}
static int Definite(const POINT *p, int n, int x, int y, int Winding, int *Inside)
{
    int i, w = 0, c = 0;
    for (i = 0; i < n; i++)
    {
        POINT a = p[i], b = p[(i + 1) % n];
        int dir = 1;
        double lo, hi, t0, t1, xa, xb;
        if (a.y == b.y) continue;
        if (a.y > b.y) { POINT t = a; a = b; b = t; dir = -1; }
        if (y < a.y || y >= b.y) continue;
        t0 = max((double)(y - 1), a.y); t1 = min((double)(y + 1), b.y);
        xa = a.x + (t0 - a.y) * (b.x - a.x) / (b.y - a.y); xb = a.x + (t1 - a.y) * (b.x - a.x) / (b.y - a.y);
        lo = min(xa, xb) - 1.5; hi = max(xa, xb) + 1.5;
        if (x >= lo && x <= hi) return 0;
        if (x > hi) { w += dir; c++; }
    }
    *Inside = Winding ? w != 0 : c & 1;
    return 1;
}
static void TestRandom(void)
{
    int Round, Wrong[2] = { 0 }, Twice = 0, Rops = 0, Checked = 0;
    for (Round = 0; Round < 2000; Round++)
    {
        POINT apt[9];
        int n = 3 + Random(6), i, x, y, In, Winding = Round & 1;
        BYTE Rop = Round & 2 ? R2_XORPEN : R2_COPYPEN;
        for (i = 0; i < n; i++) { apt[i].x = Random(W); apt[i].y = Random(H); }
        Fill(apt, n, Winding ? WINDING : ALTERNATE, Rop);
        Rops += BadRop;
        for (y = 0; y < H; y++) for (x = 0; x < W; x++)
        {
            if (Pixels[y][x] > 1) Twice++;
            if (Definite(apt, n, x, y, Winding, &In)) { Checked++; if (In != (Pixels[y][x] != 0)) Wrong[Winding]++; }
        }
    }
    Expect("enough pixels were away from the edges", Checked > 1000000);
    Expect("alternate pixels are right", Wrong[0] == 0);
    Expect("winding pixels are right", Wrong[1] == 0);
    Expect("no pixel is filled twice", Twice == 0);
    Expect("the raster operation of the DC is used", Rops == 0);
    Expect("no edges are left after random polygons", Allocations == 0);
}
static void TestDriver(void)
{
    POINT apt[] = { { 1, 1 }, { 9, 1 }, { 9, 9 } };
    DriverModes = FP_WINDINGMODE;
    Fill(apt, 3, WINDING, R2_XORPEN);
    Check("the driver gets the winding mode and the mix", "driver fill mode 2 mix 707;");
    Fill(apt, 3, ALTERNATE, R2_COPYPEN);
    Check("a driver without the alternate mode is not asked", "");
    Expect("and GDI fills instead", Spans != 0 && BadRop == 0);
    DriverModes = FP_ALTERNATEMODE;
    Fill(apt, 3, ALTERNATE, R2_COPYPEN);
    Check("the driver gets the alternate mode and the mix", "driver fill mode 1 mix d0d;");
    Fill(apt, 3, WINDING, R2_COPYPEN);
    Check("a driver without the winding mode is not asked", "");
    DriverModes = 0;
}
static void Outline(PDC pdc, const char *Name, const POINT *apt, int n, const char *Want)
{
    POINT aptCopy[8];
    memcpy(aptCopy, apt, n * sizeof(*apt));
    Expect("the polygon is outlined", IntGdiPolygon(pdc, aptCopy, n));
    Check(Name, Want);
}
static void TestWidePen(void)
{
    POINT apt[] = { { 1, 2 }, { 5, 2 }, { 5, 4 } }, Closed[] = { { 1, 2 }, { 5, 2 }, { 5, 4 }, { 1, 2 } }, Dot[] = { { 3, 3 }, { 3, 3 }, { 3, 3 } };
    DC_ATTR Attr = { ALTERNATE, R2_COPYPEN };
    BRUSH Null = { BR_IS_NULL }, Wide = { 0, TRUE }, Thin = { 0 };
    DC Dc = { 0 };
    char CallerPath;
    Dc.pdcattr = &Attr;
    Dc.dclevel.pSurface = &Screen;
    Dc.dclevel.pbrFill = &Null;
    Dc.dclevel.pbrLine = &Wide;
    Outline(&Dc, "a wide pen at the surface origin", apt, 3, "stroke 6:1,2 2:5,2 3:5,4;");
    Dc.ptlDCOrig.x = 100; Dc.ptlDCOrig.y = 50;
    Outline(&Dc, "the DC origin is not part of the path", apt, 3, "stroke 6:1,2 2:5,2 3:5,4;");
    Scale = 2;
    Outline(&Dc, "points are transformed once", apt, 3, "stroke 6:2,4 2:10,4 3:10,8;");
    Outline(&Dc, "a polygon the caller closed has no empty last line", Closed, 4, "stroke 6:2,4 2:10,4 3:10,8;");
    Outline(&Dc, "a polygon of one place keeps one line", Dot, 3, "stroke 6:6,6 3:6,6;");
    Dc.dclevel.hPath = &CallerPath;
    Outline(&Dc, "a polygon over a finished path", apt, 3, "stroke 6:2,4 2:10,4 3:10,8;");
    Expect("the finished path of the DC is kept", Dc.dclevel.hPath == &CallerPath && !DeletedCaller);
    Expect("no path stays active", Dc.dclevel.flPath == 0 && PathsAlive == 0);
    FailPath = 1;
    Expect("a path that cannot be created fails the polygon", !IntGdiPolygon(&Dc, apt, 3));
    FailPath = 0;
    Log[0] = 0;
    apt[0].x = 1; apt[0].y = 2; apt[1].x = 5; apt[1].y = 2; apt[2].x = 5; apt[2].y = 4;
    Dc.dclevel.pbrLine = &Thin;
    Outline(&Dc, "a thin pen draws at the DC origin", apt, 3, "line 102,54-110,54;line 110,54-110,58;line 110,58-102,54;");
    Scale = 1;
}
int main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    TestNested();
    TestRandom();
    TestDriver();
    TestWidePen();
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
folder = options.root / 'subsystems/win/win32k/gdi/ntgdi'
polyfill = re.sub(r'(?m)^#(?:include|define NDEBUG).*\n', '', (folder / 'polyfill.c').read_text(encoding='latin-1').replace('\r\n', '\n'))
polygon = re.search(r'(?ms)^BOOL FASTCALL\nIntGdiPolygon\(.*?^\}\n', (folder / 'fillshap.c').read_text(encoding='latin-1').replace('\r\n', '\n')).group(0)
with tempfile.TemporaryDirectory() as temp:
    source, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    source.write_text('\n'.join((HEADER, polyfill, polygon, MAIN)))
    subprocess.run([options.cc, '-std=gnu11', '-w', '-g', '-fsanitize=address,undefined', '-Werror=implicit-function-declaration', '-o', str(binary), str(source)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
