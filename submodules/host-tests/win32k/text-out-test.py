# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Glyph strings reach DrvTextOut in the documented STROBJ form, and EngTextOut renders them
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
#define _In_opt_
#define _Inout_
#define _Out_
#define _In_reads_bytes_(x)
#define IN
#define OUT
#define APIENTRY
#define NTAPI
#define FASTCALL
#define FORCEINLINE static inline
#define TRUE 1
#define FALSE 0
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s\n", #x); exit(1); } } while (0)
#define UNREFERENCED_PARAMETER(x) ((void)(x))
#define DPRINT(...) ((void)0)
#define DPRINT1(...) ((void)0)
#define CONTAINING_RECORD(p, t, f) ((t *)((char *)(p) - offsetof(t, f)))
#define FIELD_OFFSET(t, f) offsetof(t, f)
#define RtlZeroMemory(p, n) memset((p), 0, (n))
#define RtlCopyMemory(d, s, n) memcpy((d), (s), (n))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
typedef void VOID, *PVOID, *HSURF, *DHSURF, *DHPDEV, *HDEV, *HBITMAP;
typedef int BOOL;
typedef unsigned char BOOLEAN, BYTE, *PBYTE;
typedef int32_t LONG, FIX;
typedef int64_t LONGLONG;
typedef intptr_t LONG_PTR;
typedef uint32_t ULONG, FLONG, DWORD, ROP4, MIX, HGLYPH;
typedef uintptr_t ULONG_PTR;
typedef size_t SIZE_T;
typedef uint16_t USHORT, WCHAR, *LPWSTR;
typedef union { LONGLONG QuadPart; } LARGE_INTEGER;
typedef struct { LARGE_INTEGER x, y; } POINTQF;
typedef struct { LONG left, top, right, bottom; } RECTL, *PRECTL;
typedef struct { LONG x, y; } POINTL, *PPOINTL;
typedef struct { LONG cx, cy; } SIZEL, SIZE;
typedef struct { POINTL ptlOrigin; SIZEL sizlBitmap; BYTE aj[1]; } GLYPHBITS;
typedef struct PATHOBJ PATHOBJ;
typedef union { GLYPHBITS *pgb; PATHOBJ *ppo; } GLYPHDEF;
typedef struct { HGLYPH hg; GLYPHDEF *pgdf; POINTL ptl; } GLYPHPOS, *PGLYPHPOS;
typedef struct { GLYPHDEF gdf; HGLYPH hg; FIX fxD, fxA, fxAB, fxInkTop, fxInkBottom; RECTL rclInk; POINTQF ptqD; } GLYPHDATA;
typedef struct { ULONG cGlyphs; FLONG flAccel; ULONG ulCharInc; RECTL rclBkGround; GLYPHPOS *pgp; LPWSTR pwszOrg; } STROBJ;
typedef struct { ULONG iUniq, iFace, cxMax; FLONG flFontType; ULONG_PTR iTTUniq, iFile; SIZE sizLogResPpi; ULONG ulStyleSize; PVOID pvConsumer, pvProducer; } FONTOBJ;
typedef struct { ULONG cjThis; FLONG flCaps; ULONG cGlyphsSupported, cjMaxGlyph1, cjMaxGlyph4, cjMaxGlyph8, cjMaxGlyph32; } FONTINFO, *PFONTINFO;
typedef struct { DHSURF dhsurf; HSURF hsurf; DHPDEV dhpdev; HDEV hdev; SIZEL sizlBitmap; ULONG cjBits; PVOID pvBits, pvScan0; LONG lDelta; ULONG iUniq, iBitmapFormat; USHORT iType, fjBitmap; } SURFOBJ;
typedef struct { ULONG iUniq; RECTL rclBounds; BYTE iDComplexity, iFComplexity, iMode, fjOptions; } CLIPOBJ;
typedef struct { CLIPOBJ; RECTL *Rects; ULONG iDirection; DWORD RectCount; } XCLIPOBJ;
typedef struct { ULONG c; RECTL arcl[1]; } ENUMRECTS;
typedef struct { ULONG iSolidColor; PVOID pvRbrush; FLONG flColorType; } BRUSHOBJ;
typedef struct { int Unused; } XLATEOBJ;
typedef struct { XLATEOBJ xlo; } EXLATEOBJ;
typedef struct { int Unused; } PALETTE;
typedef struct { int Unused; } BASEOBJECT;
typedef struct { BASEOBJECT BaseObject; SURFOBJ SurfObj; FLONG flags; PALETTE *ppal; } SURFACE;
typedef BOOL (*PFN_DrvTextOut)(SURFOBJ *, STROBJ *, FONTOBJ *, CLIPOBJ *, RECTL *, RECTL *, BRUSHOBJ *, BRUSHOBJ *, POINTL *, MIX);
typedef VOID (*PFN_DrvDestroyFont)(FONTOBJ *);
typedef struct { PFN_DrvTextOut TextOut; PFN_DrvDestroyFont DestroyFont; } DRIVER_FUNCTIONS;
typedef struct { DRIVER_FUNCTIONS DriverFunctions; } PDEVOBJ;
enum { PagedPool = 1, GDITAG_TEXT = 2, GDITAG_CLIPOBJ = 3 };
enum { STYPE_BITMAP = 0, STYPE_DEVICE = 1, STYPE_DEVBITMAP = 3, BMF_8BPP = 3 };
enum { DC_TRIVIAL = 0, DC_RECT = 1, DC_COMPLEX = 3, FC_RECT = 1, FC_RECT4 = 2, FC_COMPLEX = 3, TC_RECTANGLES = 0, CD_ANY = 4 };
enum { ERROR_INVALID_PARAMETER = 87, ERROR_NOT_SUPPORTED = 50 };
#define DDI_ERROR 0xFFFFFFFF
#define BMF_TOPDOWN 0x0001
#define HOOK_TEXTOUT 0x00000008
#define GCAPS_GRAY16 0x01000000
#define FO_TYPE_RASTER 1
#define FO_TYPE_TRUETYPE 4
#define FO_GRAY16 0x00010000
#define FO_NOGRAY16 0x00020000
#define FO_GLYPHBITS 1
#define FO_PATHOBJ 2
#define SO_VERTICAL 0x00000004
#define SO_REVERSED 0x00000008
#define SO_BREAK_EXTRA 0x00000400
#define SO_CHARACTER_EXTRA 0x00000800
#define R2_COPYPEN 13
#define R2_XORPEN 7
#define ROP4_PATCOPY 0xF0F0
#define WIDTH_BYTES_ALIGN32(cx, bpp) ((((cx) * (bpp) + 31) & ~31) >> 3)

static char Log[4096];
static void Note(const char *What) { strcat(Log, What); strcat(Log, ";"); }
static ULONG LastError;
static VOID EngSetLastError(ULONG e) { LastError = e; }
static int Allocations, FailAllocationAfter = -1;
static PVOID ExAllocatePoolWithTag(int t, SIZE_T n, ULONG tag) { if (FailAllocationAfter == 0) return NULL; if (FailAllocationAfter > 0) FailAllocationAfter--; Allocations++; return malloc(n); }
static VOID ExFreePoolWithTag(PVOID p, ULONG tag) { Allocations--; free(p); }
static PVOID EngAllocMem(ULONG f, ULONG n, ULONG tag) { return ExAllocatePoolWithTag(PagedPool, n, tag); }
static VOID EngFreeMem(PVOID p) { ExFreePoolWithTag(p, 0); }
static BOOL RECTL_bIsEmptyRect(const RECTL *r) { return r->left >= r->right || r->top >= r->bottom; }
static BOOL RECTL_bIntersectRect(RECTL *d, const RECTL *a, const RECTL *b)
{
    RECTL t;
    t.left = a->left > b->left ? a->left : b->left;
    t.top = a->top > b->top ? a->top : b->top;
    t.right = a->right < b->right ? a->right : b->right;
    t.bottom = a->bottom < b->bottom ? a->bottom : b->bottom;
    *d = t;
    return !RECTL_bIsEmptyRect(d);
}
static BOOL RECTL_bUnionRect(RECTL *d, const RECTL *a, const RECTL *b)
{
    RECTL t;
    t.left = min(a->left, b->left); t.top = min(a->top, b->top);
    t.right = max(a->right, b->right); t.bottom = max(a->bottom, b->bottom);
    *d = t;
    return TRUE;
}
static PALETTE gpalRGB;
static VOID EXLATEOBJ_vInitialize(EXLATEOBJ *p, PALETTE *a, PALETTE *b, ULONG c, ULONG d, ULONG e) { Note("xlate"); }
static VOID EXLATEOBJ_vCleanup(EXLATEOBJ *p) { }
static SURFACE MaskSurface;
static HBITMAP EngCreateBitmap(SIZEL s, LONG w, ULONG f, FLONG fl, PVOID bits)
{
    if (f != BMF_8BPP || !(fl & BMF_TOPDOWN) || w < s.cx || bits) { Note("bad mask format"); return NULL; }
    MaskSurface.SurfObj.sizlBitmap = s;
    MaskSurface.SurfObj.lDelta = w;
    MaskSurface.SurfObj.iBitmapFormat = f;
    MaskSurface.SurfObj.pvScan0 = MaskSurface.SurfObj.pvBits = calloc(1, (size_t)w * s.cy);
    return (HBITMAP)&MaskSurface;
}
static SURFOBJ *EngLockSurface(HSURF h) { return &((SURFACE *)h)->SurfObj; }
static VOID EngUnlockSurface(SURFOBJ *p) { }
static BOOL EngDeleteSurface(HSURF h) { free(((SURFACE *)h)->SurfObj.pvBits); memset(&MaskSurface, 0, sizeof(MaskSurface)); return TRUE; }
static BRUSHOBJ *LastFill;
static RECTL LastFillRect;
static BOOL EngBitBlt(SURFOBJ *a, SURFOBJ *b, SURFOBJ *c, CLIPOBJ *d, XLATEOBJ *e, RECTL *f, POINTL *g, POINTL *h, BRUSHOBJ *i, POINTL *j, ROP4 k)
{
    char t[96];
    snprintf(t, sizeof(t), "fill %ld,%ld,%ld,%ld color %lu rop %lx", (long)f->left, (long)f->top, (long)f->right, (long)f->bottom, (unsigned long)i->iSolidColor, (unsigned long)k);
    Note(t);
    return TRUE;
}
static BOOL IntEngMaskBlt(SURFOBJ *pso, SURFOBJ *psoMask, CLIPOBJ *pco, XLATEOBJ *a, XLATEOBJ *b, RECTL *prcl, POINTL *pptlMask, BRUSHOBJ *pbo, POINTL *pptlOrg, BOOL bSubpixel, BOOL bStandard)
{
    char t[512];
    int n, x, y;
    n = snprintf(t, sizeof(t), "mask %ld,%ld,%ld,%ld from %ld,%ld color %lu %s%s:", (long)prcl->left, (long)prcl->top, (long)prcl->right, (long)prcl->bottom,
                 (long)pptlMask->x, (long)pptlMask->y, (unsigned long)pbo->iSolidColor, bSubpixel ? "subpixel " : "", bStandard ? "gray" : "mono");
    for (y = 0; y < prcl->bottom - prcl->top && n < 480; y++)
    {
        n += snprintf(t + n, sizeof(t) - n, " ");
        for (x = 0; x < prcl->right - prcl->left && n < 480; x++)
            n += snprintf(t + n, sizeof(t) - n, "%02x", ((BYTE *)psoMask->pvScan0)[(y + pptlMask->y) * psoMask->lDelta + x + pptlMask->x]);
    }
    Note(t);
    return TRUE;
}
'''

MAIN = r'''
static int Cases, Failures;
static void Expect(const char *Name, int Ok)
{
    Cases++;
    if (!Ok)
    {
        Failures++;
        printf("FAIL %s\n", Name);
    }
}
static void Check(const char *Name, const char *Want)
{
    Cases++;
    if (strcmp(Log, Want))
    {
        Failures++;
        printf("FAIL %s: did \"%s\", should do \"%s\"\n", Name, Log, Want);
    }
    Log[0] = 0;
}

#ifdef HAVE_ESTROBJ
static const SIZE Ppi = { 96, 96 };
static POINTL Pt(LONG x, LONG y) { POINTL p = { x, y }; return p; }
static POINTQF Adv(LONGLONG x) { POINTQF q; q.x.QuadPart = x; q.y.QuadPart = 0; return q; }

static STROBJ *DriverString;
static FONTOBJ *DriverFont;
static CLIPOBJ *DriverClip;
static int DriverCaches, FontsDestroyed;
static BOOL DriverResult = TRUE;
static BOOL DrvTextOut(SURFOBJ *pso, STROBJ *pstro, FONTOBJ *pfo, CLIPOBJ *pco, RECTL *prclExtra, RECTL *prclOpaque, BRUSHOBJ *pboFore, BRUSHOBJ *pboOpaque, POINTL *pptlOrg, MIX mix)
{
    char t[128];
    ULONG c;
    PGLYPHPOS pgp;
    BOOL bMore;
    snprintf(t, sizeof(t), "DrvTextOut mix %lx extra %s opaque %s fore %lu", (unsigned long)mix, prclExtra ? "set" : "null", prclOpaque ? "set" : "null", (unsigned long)pboFore->iSolidColor);
    Note(t);
    DriverString = pstro;
    DriverFont = pfo;
    DriverClip = pco;
    STROBJ_vEnumStart(pstro);
    bMore = STROBJ_bEnum(pstro, &c, &pgp);
    snprintf(t, sizeof(t), "enum %lu more %d", (unsigned long)c, bMore);
    Note(t);
    if (DriverCaches)
        pfo->pvConsumer = malloc(16);
    return DriverResult;
}
static VOID DrvDestroyFont(FONTOBJ *pfo)
{
    Note("DrvDestroyFont");
    FontsDestroyed++;
    free(pfo->pvConsumer);
    pfo->pvConsumer = NULL;
}

static void TestPolicy(void)
{
    Expect("plain GDI text without a hooked DrvTextOut", EngpSelectTextGlyphs(FALSE, TRUE, FALSE, GCAPS_GRAY16) == EngpTextGlyphsGdi);
    Expect("monochrome text goes to DrvTextOut", EngpSelectTextGlyphs(TRUE, TRUE, FALSE, 0) == EngpTextGlyphsMono);
    Expect("antialiased text goes to a GCAPS_GRAY16 driver", EngpSelectTextGlyphs(TRUE, FALSE, TRUE, GCAPS_GRAY16) == EngpTextGlyphsGray16);
    Expect("antialiased text stays in GDI without GCAPS_GRAY16", EngpSelectTextGlyphs(TRUE, FALSE, TRUE, 0) == EngpTextGlyphsGdi);
    Expect("ClearType and other smoothing stay in GDI", EngpSelectTextGlyphs(TRUE, FALSE, FALSE, GCAPS_GRAY16) == EngpTextGlyphsGdi);
    Expect("monochrome glyph rows are byte aligned", EngpGlyphRowBytes(10, FALSE) == 2 && EngpGlyphRowBytes(8, FALSE) == 1);
    Expect("4 bpp glyph rows are byte aligned", EngpGlyphRowBytes(3, TRUE) == 2 && EngpGlyphRowBytes(4, TRUE) == 2);
    Expect("glyph bits are DWORD padded", EngpGlyphBitsSize(10, 3, FALSE) == 24 && EngpGlyphBitsSize(1, 1, FALSE) == 20);
}

static void TestMonochromeString(void)
{
    static const BYTE Coverage[3 * 12] =
    {
        0xFF, 0x00, 0x80, 0x7F, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xFF, 0x11, 0x22,
        0x00, 0xFF, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x33, 0x44,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xFF, 0x55, 0x66,
    };
    static const BYTE Dot[1] = { 0xFF };
    ESTROBJ estro;
    ULONG c;
    PGLYPHPOS pgp;
    GLYPHBITS *pgb;
    GLYPHDATA *pgd;
    PVOID pv;
    HGLYPH hg;
    FONTINFO fi;
    POINTQF w[2];
    FONTOBJ Foreign = { 0 };

    Expect("ESTROBJ_bInit", ESTROBJ_bInit(&estro, 4, FO_TYPE_TRUETYPE, 1252, Ppi));
    Expect("first glyph", ESTROBJ_bAddGlyph(&estro, Coverage, 12, 10, 3, Pt(1, -9), Pt(20, 30), Adv(7LL << 36)));
    Expect("second glyph", ESTROBJ_bAddGlyph(&estro, Dot, 1, 1, 1, Pt(0, -2), Pt(27, 30), Adv(2LL << 36)));
    ESTROBJ_vFinalize(&estro);

    Expect("the STROBJ counts its glyphs", estro.StrObj.cGlyphs == 2);
    Expect("the whole GLYPHPOS array is published", estro.StrObj.pgp != NULL);
    Expect("no fixed pitch is claimed", estro.StrObj.ulCharInc == 0);
    Expect("the background box bounds every glyph",
           estro.StrObj.rclBkGround.left == 21 && estro.StrObj.rclBkGround.top == 21 &&
           estro.StrObj.rclBkGround.right == 31 && estro.StrObj.rclBkGround.bottom == 29);
    Expect("cxMax is the widest glyph", estro.FontObj.cxMax == 10);
    Expect("the FONTOBJ is not cacheable across calls", estro.FontObj.iUniq == 0);
    Expect("the FONTOBJ reports monochrome glyphs", !(estro.FontObj.flFontType & FO_GRAY16));
    Expect("the code page is kept", STROBJ_dwGetCodePage(&estro.StrObj) == 1252);

    STROBJ_vEnumStart(&estro.StrObj);
    c = 99; pgp = NULL;
    Expect("STROBJ_bEnum returns the last batch", STROBJ_bEnum(&estro.StrObj, &c, &pgp) == FALSE);
    Expect("STROBJ_bEnum returns every glyph", c == 2 && pgp == estro.StrObj.pgp);
    Expect("positions are the character origins", pgp[0].ptl.x == 20 && pgp[0].ptl.y == 30 && pgp[1].ptl.x == 27);
    c = 99;
    Expect("a finished enumeration stays finished", STROBJ_bEnum(&estro.StrObj, &c, &pgp) == FALSE && c == 0);
    STROBJ_vEnumStart(&estro.StrObj);
    c = 0;
    Expect("STROBJ_vEnumStart restarts the enumeration", STROBJ_bEnum(&estro.StrObj, &c, &pgp) == FALSE && c == 2);
    STROBJ_vEnumStart(&estro.StrObj);
    c = 0;
    Expect("STROBJ_bEnumPositionsOnly", STROBJ_bEnumPositionsOnly(&estro.StrObj, &c, &pgp) == FALSE && c == 2 && pgp[1].ptl.x == 27);

    pgb = pgp[0].pgdf->pgb;
    Expect("glyph origin", pgb->ptlOrigin.x == 1 && pgb->ptlOrigin.y == -9);
    Expect("glyph size", pgb->sizlBitmap.cx == 10 && pgb->sizlBitmap.cy == 3);
    Expect("1 bpp rows, most significant bit leftmost, threshold at half coverage",
           pgb->aj[0] == 0xA0 && pgb->aj[1] == 0xC0 && pgb->aj[2] == 0x40 && pgb->aj[3] == 0x00 &&
           pgb->aj[4] == 0x00 && pgb->aj[5] == 0x40);
    Expect("glyph bits are DWORD aligned", ((uintptr_t)pgb & 3) == 0 && ((uintptr_t)pgp[1].pgdf->pgb & 3) == 0);
    Expect("the second glyph", pgp[1].pgdf->pgb->aj[0] == 0x80 && pgp[1].pgdf->pgb->ptlOrigin.y == -2);

    hg = pgp[1].hg;
    pv = NULL;
    Expect("FONTOBJ_cGetGlyphs bitmaps", FONTOBJ_cGetGlyphs(&estro.FontObj, FO_GLYPHBITS, 1, &hg, &pv) == 1);
    pgd = pv;
    Expect("FONTOBJ_cGetGlyphs returns the glyph's GLYPHDATA", pgd != NULL && pgd->gdf.pgb == pgp[1].pgdf->pgb && pgd->hg == hg);
    Expect("FONTOBJ_cGetGlyphs has no outlines", FONTOBJ_cGetGlyphs(&estro.FontObj, FO_PATHOBJ, 1, &hg, &pv) == 0);
    hg = 2;
    Expect("FONTOBJ_cGetGlyphs rejects an unknown handle", FONTOBJ_cGetGlyphs(&estro.FontObj, FO_GLYPHBITS, 1, &hg, &pv) == 0);
    hg = 0;
    Expect("FONTOBJ_cGetGlyphs rejects another font", FONTOBJ_cGetGlyphs(&Foreign, FO_GLYPHBITS, 1, &hg, &pv) == 0);

    memset(&fi, 0xCC, sizeof(fi));
    FONTOBJ_vGetInfo(&estro.FontObj, sizeof(fi), &fi);
    Expect("FONTOBJ_vGetInfo", fi.cjThis == sizeof(fi) && fi.cjMaxGlyph1 == 24 && fi.cjMaxGlyph4 == 0 && fi.cGlyphsSupported == 2);

    Expect("STROBJ_bGetAdvanceWidths", STROBJ_bGetAdvanceWidths(&estro.StrObj, 0, 2, w) &&
           w[0].x.QuadPart == (7LL << 36) && w[1].x.QuadPart == (2LL << 36));
    Expect("STROBJ_bGetAdvanceWidths past the string", !STROBJ_bGetAdvanceWidths(&estro.StrObj, 1, 2, w));
    Expect("no extra spacing", STROBJ_fxCharacterExtra(&estro.StrObj) == 0 && STROBJ_fxBreakExtra(&estro.StrObj) == 0);

    ESTROBJ_vCleanup(&estro);
    Expect("ESTROBJ_vCleanup frees everything", Allocations == 0);
}

static void TestGray16(void)
{
    static const BYTE Coverage[2 * 4] = { 0x00, 0xFF, 0x88, 0x00, 0x11, 0x77, 0xEE, 0x00 };
    ESTROBJ estro;
    GLYPHBITS *pgb;
    FONTINFO fi;

    Expect("ESTROBJ_bInit gray", ESTROBJ_bInit(&estro, 1, FO_TYPE_TRUETYPE | FO_GRAY16, 0, Ppi));
    Expect("gray glyph", ESTROBJ_bAddGlyph(&estro, Coverage, 4, 3, 2, Pt(0, 0), Pt(0, 0), Adv(0)));
    ESTROBJ_vFinalize(&estro);
    pgb = estro.pgp[0].pgdf->pgb;
    Expect("4 bpp alpha, high nibble leftmost, 0..15",
           pgb->aj[0] == 0x0F && pgb->aj[1] == 0x80 && pgb->aj[2] == 0x17 && pgb->aj[3] == 0xE0);
    FONTOBJ_vGetInfo(&estro.FontObj, sizeof(fi), &fi);
    Expect("FONTOBJ_vGetInfo gray", fi.cjMaxGlyph4 == 20 && fi.cjMaxGlyph1 == 0);
    ESTROBJ_vCleanup(&estro);
}

static void TestManyGlyphs(void)
{
    static BYTE Coverage[32 * 32];
    ESTROBJ estro;
    ULONG i;
    int Ok = 1;

    memset(Coverage, 0xFF, sizeof(Coverage));
    Expect("ESTROBJ_bInit many", ESTROBJ_bInit(&estro, 300, FO_TYPE_TRUETYPE, 0, Ppi));
    for (i = 0; i < 300; i++)
        Ok &= ESTROBJ_bAddGlyph(&estro, Coverage, 32, 32, 32, Pt(0, -32), Pt(i * 33, 40), Adv(0));
    Expect("the glyph bits grow past their first buffer", Ok);
    ESTROBJ_vFinalize(&estro);
    for (i = 0; i < 300; i++)
    {
        GLYPHBITS *pgb = estro.pgp[i].pgdf->pgb;
        Ok &= pgb->sizlBitmap.cx == 32 && pgb->ptlOrigin.y == -32 && pgb->aj[0] == 0xFF && pgb->aj[127] == 0xFF &&
              (PBYTE)pgb >= estro.pjBits && (PBYTE)pgb + EngpGlyphBitsSize(32, 32, FALSE) <= estro.pjBits + estro.cjBitsUsed;
    }
    Expect("every glyph points into the final buffer", Ok);
    ESTROBJ_vCleanup(&estro);
    Expect("no leak after growth", Allocations == 0);

    FailAllocationAfter = 0;
    Expect("ESTROBJ_bInit reports allocation failure", !ESTROBJ_bInit(&estro, 4, FO_TYPE_TRUETYPE, 0, Ppi));
    FailAllocationAfter = 1;
    Expect("ESTROBJ_bInit reports the second allocation failing", !ESTROBJ_bInit(&estro, 4, FO_TYPE_TRUETYPE, 0, Ppi));
    FailAllocationAfter = -1;
    Expect("no leak after a failed init", Allocations == 0);
    Expect("ESTROBJ_bInit again", ESTROBJ_bInit(&estro, 4, FO_TYPE_TRUETYPE, 0, Ppi));
    FailAllocationAfter = 0;
    Expect("ESTROBJ_bAddGlyph reports allocation failure", !ESTROBJ_bAddGlyph(&estro, Coverage, 32, 32, 32, Pt(0, 0), Pt(0, 0), Adv(0)));
    FailAllocationAfter = -1;
    Expect("a failed glyph is not counted", estro.StrObj.cGlyphs == 0);
    ESTROBJ_vCleanup(&estro);
    Expect("no leak after a failed glyph", Allocations == 0);
}

static void TestDriverCall(void)
{
    static const BYTE Dot[1] = { 0xFF };
    static PDEVOBJ Device;
    static SURFACE Screen;
    static PALETTE Palette;
    ESTROBJ estro;
    CLIPOBJ Clip = { 0 };
    BRUSHOBJ Fore = { 5 }, Back = { 9 };
    POINTL Org = { 0, 0 };

    Device.DriverFunctions.TextOut = DrvTextOut;
    Device.DriverFunctions.DestroyFont = DrvDestroyFont;
    Screen.SurfObj.hdev = (HDEV)&Device;
    Screen.flags = HOOK_TEXTOUT;
    Screen.ppal = &Palette;

    ESTROBJ_bInit(&estro, 1, FO_TYPE_TRUETYPE, 0, Ppi);
    ESTROBJ_bAddGlyph(&estro, Dot, 1, 1, 1, Pt(0, 0), Pt(3, 4), Adv(0));
    ESTROBJ_vFinalize(&estro);
    Expect("IntEngTextOut", IntEngTextOut(&Screen.SurfObj, &estro, &Clip, &Fore, &Back, &Org));
    Check("DrvTextOut gets the whole string with the copy mix and no opaque rectangle",
          "DrvTextOut mix d0d extra null opaque null fore 5;enum 1 more 0;");
    Expect("DrvTextOut gets the STROBJ, FONTOBJ and clip", DriverString == &estro.StrObj && DriverFont == &estro.FontObj && DriverClip == &Clip);

    DriverCaches = 1;
    Expect("IntEngTextOut with a caching driver", IntEngTextOut(&Screen.SurfObj, &estro, &Clip, &Fore, &Back, &Org));
    Check("a driver's font cache is released after the call", "DrvTextOut mix d0d extra null opaque null fore 5;enum 1 more 0;DrvDestroyFont;");
    Expect("pvConsumer is cleared", estro.FontObj.pvConsumer == NULL && FontsDestroyed == 1);
    DriverCaches = 0;

    DriverResult = FALSE;
    Expect("a DrvTextOut failure is reported", !IntEngTextOut(&Screen.SurfObj, &estro, &Clip, &Fore, &Back, &Org));
    Log[0] = 0;
    DriverResult = TRUE;
    ESTROBJ_vCleanup(&estro);
}

static void TestEngTextOut(void)
{
    static const BYTE Coverage[2 * 3] = { 0xFF, 0x00, 0xFF, 0x00, 0xFF, 0x00 };
    static const BYTE Gray[1 * 2] = { 0x88, 0xFF };
    static SURFACE Screen;
    static PALETTE Palette;
    ESTROBJ estro;
    CLIPOBJ Clip = { 0 };
    BRUSHOBJ Fore = { 5 }, Back = { 9 };
    POINTL Org = { 0, 0 };
    RECTL Opaque = { 0, 0, 40, 20 };

    Screen.SurfObj.iType = STYPE_BITMAP;
    Screen.SurfObj.sizlBitmap.cx = 64;
    Screen.SurfObj.sizlBitmap.cy = 64;
    Screen.ppal = &Palette;

    ESTROBJ_bInit(&estro, 3, FO_TYPE_TRUETYPE, 0, Ppi);
    ESTROBJ_bAddGlyph(&estro, Coverage, 3, 3, 2, Pt(1, -2), Pt(10, 12), Adv(0));
    ESTROBJ_bAddGlyph(&estro, Coverage, 3, 3, 2, Pt(-2, -1), Pt(1, 0), Adv(0));
    ESTROBJ_vFinalize(&estro);

    Expect("EngTextOut", EngTextOut(&Screen.SurfObj, &estro.StrObj, &estro.FontObj, &Clip, NULL, &Opaque, &Fore, &Back, &Org, 0x0D0D));
    Check("EngTextOut paints the opaque rectangle, then every glyph through its mask",
          "fill 0,0,40,20 color 9 rop f0f0;xlate;xlate;mask 11,10,14,12 from 0,0 color 5 mono: ff00ff 00ff00;mask 0,0,2,1 from 1,1 color 5 mono: ff00;");
    Log[0] = 0;

    Screen.SurfObj.iType = STYPE_DEVBITMAP;
    Log[0] = 0;
    Expect("EngTextOut refuses a device-managed surface", !EngTextOut(&Screen.SurfObj, &estro.StrObj, &estro.FontObj, &Clip, NULL, NULL, &Fore, &Back, &Org, 0x0D0D));
    Check("nothing drawn on a device-managed surface", "");
    Screen.SurfObj.iType = STYPE_BITMAP;

    Expect("EngTextOut refuses a mix it cannot render", !EngTextOut(&Screen.SurfObj, &estro.StrObj, &estro.FontObj, &Clip, NULL, NULL, &Fore, &Back, &Org, 0x0D07));
    Check("nothing drawn with another mix", "");

    estro.StrObj.ulCharInc = 6;
    Expect("EngTextOut fixed pitch", EngTextOut(&Screen.SurfObj, &estro.StrObj, &estro.FontObj, &Clip, NULL, NULL, &Fore, &Back, &Org, 0x0D0D));
    Check("fixed pitch places the glyphs after the first by ulCharInc",
          "xlate;xlate;mask 11,10,14,12 from 0,0 color 5 mono: ff00ff 00ff00;mask 14,11,17,13 from 0,0 color 5 mono: ff00ff 00ff00;");
    estro.StrObj.ulCharInc = 0;
    ESTROBJ_vCleanup(&estro);

    ESTROBJ_bInit(&estro, 1, FO_TYPE_TRUETYPE | FO_GRAY16, 0, Ppi);
    ESTROBJ_bAddGlyph(&estro, Gray, 2, 2, 1, Pt(0, 0), Pt(5, 5), Adv(0));
    ESTROBJ_vFinalize(&estro);
    Expect("EngTextOut gray", EngTextOut(&Screen.SurfObj, &estro.StrObj, &estro.FontObj, &Clip, NULL, NULL, &Fore, &Back, &Org, 0x0D0D));
    Check("4 bpp alpha becomes 8 bit coverage", "xlate;xlate;mask 5,5,7,6 from 0,0 color 5 gray: 88ff;");
    ESTROBJ_vCleanup(&estro);
    Expect("no leak after EngTextOut", Allocations == 0);
}

#ifdef HAVE_PAN_TEXTOUT
static void TestPanTextOut(void)
{
    static const BYTE Dot[1] = { 0xFF };
    static SURFACE Device, Shadow;
    static PALETTE Palette;
    static PANDEV Pan;
    ESTROBJ estro;
    CLIPOBJ Clip = { 0 };
    BRUSHOBJ Fore = { 5 }, Back = { 9 };
    POINTL Org = { 0, 0 };

    Shadow.SurfObj.iType = STYPE_BITMAP;
    Shadow.SurfObj.sizlBitmap.cx = 16;
    Shadow.SurfObj.sizlBitmap.cy = 16;
    Shadow.ppal = &Palette;
    Pan.psoShadow = &Shadow.SurfObj;
    Device.SurfObj.iType = STYPE_DEVICE;
    Device.SurfObj.dhpdev = (DHPDEV)&Pan;

    ESTROBJ_bInit(&estro, 1, FO_TYPE_TRUETYPE, 0, Ppi);
    ESTROBJ_bAddGlyph(&estro, Dot, 1, 1, 1, Pt(0, 0), Pt(3, 4), Adv(0));
    ESTROBJ_vFinalize(&estro);
    Expect("PanTextOut", PanTextOut(&Device.SurfObj, &estro.StrObj, &estro.FontObj, &Clip, NULL, NULL, &Fore, &Back, &Org, 0x0D0D));
    Check("the panning display draws text in its shadow surface, then shows it", "xlate;xlate;mask 3,4,4,5 from 0,0 color 5 mono: ff;pan sync;");
    ESTROBJ_vCleanup(&estro);
}
#endif
#endif

#ifdef HAVE_CLIP_INTERSECT
static void TestClipIntersect(void)
{
    static RECTL Rects[3] = { { 0, 0, 10, 10 }, { 20, 0, 30, 10 }, { 0, 10, 30, 20 } };
    XCLIPOBJ Dc = { 0 }, Out;
    RECTL r = { 5, 5, 25, 15 }, Far = { 50, 50, 60, 60 }, Inside = { 2, 2, 4, 4 };
    ULONG c;

    Dc.iDComplexity = DC_COMPLEX;
    Dc.rclBounds.right = 30;
    Dc.rclBounds.bottom = 20;
    Dc.Rects = Rects;
    Dc.RectCount = 3;
    Expect("IntEngIntersectClipRect", IntEngIntersectClipRect(&Out, &Dc, &r, &c));
    Expect("the clipped region keeps the DC's shape",
           c == 3 && Out.iDComplexity == DC_COMPLEX && Out.RectCount == 3 &&
           Out.Rects[0].left == 5 && Out.Rects[0].top == 5 && Out.Rects[0].right == 10 && Out.Rects[0].bottom == 10 &&
           Out.Rects[1].left == 20 && Out.Rects[1].right == 25 &&
           Out.Rects[2].left == 5 && Out.Rects[2].top == 10 && Out.Rects[2].right == 25 && Out.Rects[2].bottom == 15 &&
           Out.rclBounds.left == 5 && Out.rclBounds.top == 5 && Out.rclBounds.right == 25 && Out.rclBounds.bottom == 15);
    IntEngFreeClipResources(&Out);
    Expect("IntEngIntersectClipRect one rectangle", IntEngIntersectClipRect(&Out, &Dc, &Inside, &c));
    Expect("one rectangle stays a rectangle", c == 1 && Out.iDComplexity == DC_RECT && Out.rclBounds.left == 2 && Out.rclBounds.right == 4);
    IntEngFreeClipResources(&Out);
    Expect("IntEngIntersectClipRect disjoint", IntEngIntersectClipRect(&Out, &Dc, &Far, &c));
    Expect("a disjoint rectangle clips everything", c == 0);
    IntEngFreeClipResources(&Out);
    Dc.iDComplexity = DC_RECT;
    Expect("IntEngIntersectClipRect with a rectangular DC", IntEngIntersectClipRect(&Out, &Dc, &r, &c));
    Expect("a rectangular DC clips to the intersection", c == 1 && Out.rclBounds.left == 5 && Out.rclBounds.right == 25 && Out.rclBounds.bottom == 15);
    IntEngFreeClipResources(&Out);
    Dc.iDComplexity = DC_COMPLEX;
    FailAllocationAfter = 0;
    Expect("IntEngIntersectClipRect reports allocation failure", !IntEngIntersectClipRect(&Out, &Dc, &r, &c));
    FailAllocationAfter = -1;
    Expect("no leak after clip intersection", Allocations == 0);
}
#endif

int main(void)
{
#ifdef HAVE_ESTROBJ
    TestPolicy();
    TestMonochromeString();
    TestGray16();
    TestManyGlyphs();
    TestDriverCall();
    TestEngTextOut();
#ifdef HAVE_PAN_TEXTOUT
    TestPanTextOut();
#else
    Expect("the panning display renders DrvTextOut", 0);
#endif
#else
    Expect("win32k builds STROBJ glyph strings for DrvTextOut", 0);
#endif
#ifdef HAVE_CLIP_INTERSECT
    TestClipIntersect();
#else
    Expect("win32k intersects the DC clip with the ETO_CLIPPED rectangle", 0);
#endif
    printf("%d cases, %d failures\n", Cases, Failures);
    return Failures != 0;
}
'''

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--cc', required=True)
options = parser.parse_args()
folder = options.root / 'subsystems/win/win32k/gdi/eng'
def read(name):
    path = folder / name
    return path.read_text(errors='replace').replace('\r\n', '\n') if path.exists() else ''
def function(source, name):
    found = re.search(r'(?ms)^(?:[A-Za-z_][A-Za-z_ *]*\n)+' + name + r'\(.*?^\}\n', source)
    return found.group(0) if found else ''
textobj, textout, string, clip, pandisp = read('textobj.h'), read('textout.c'), read('string.c'), read('clip.c'), read('pandisp.c')
code = [HEADER]
builder = ['EngpReserveGlyphBits', 'ESTROBJ_bInit', 'ESTROBJ_bAddGlyph', 'ESTROBJ_vFinalize', 'ESTROBJ_vCleanup',
           'EngpEstrobjFromFontObj', 'FONTOBJ_cGetGlyphs', 'FONTOBJ_vGetInfo']
strobj = ['EngpEstrobjFromStrObj', 'STROBJ_bEnum', 'STROBJ_dwGetCodePage', 'STROBJ_vEnumStart', 'STROBJ_bEnumPositionsOnly',
          'STROBJ_bGetAdvanceWidths', 'STROBJ_fxBreakExtra', 'STROBJ_fxCharacterExtra']
render = ['IntEngTextOut', 'EngpNextGlyph', 'EngTextOut']
parts = [function(textout, n) for n in builder] + [function(string, n) for n in strobj] + [function(textout, n) for n in render]
if textobj and all(parts) and 'ESTROBJ' in string:
    body = re.sub(r'(?m)^#pragma once\n', '', textobj)
    code += ['#define HAVE_ESTROBJ', '#define ESTROBJ_MIN_BITS 1024',
             '#define ESTROBJ_MIX_COPYPEN ((MIX)((R2_COPYPEN << 8) | R2_COPYPEN))', body,
             'VOID STROBJ_vEnumStart(STROBJ *); BOOL STROBJ_bEnum(STROBJ *, ULONG *, PGLYPHPOS *);']
    code += parts
    pan = function(pandisp, 'PanTextOut')
    pandev = re.search(r'(?ms)^typedef struct _PANDEV\n.*?^\} PANDEV, \*PPANDEV;\n', pandisp)
    if pan and pandev and 'UNIMPLEMENTED' not in pan:
        code += ['#define HAVE_PAN_TEXTOUT', 'typedef PVOID PFN; enum { INDEX_LAST = 1 };', pandev.group(0),
                 'static PVOID gPan;', 'static BOOL PanSynchronize(PVOID dhpdev, RECTL *prcl) { Note("pan sync"); return TRUE; }', pan]
intersect = function(clip, 'IntEngIntersectClipRect')
if intersect:
    code += ['#define HAVE_CLIP_INTERSECT', function(clip, 'IntEngInitClipObj'), function(clip, 'IntEngFreeClipResources'),
             function(clip, 'IntEngUpdateClipRegion'), intersect]
code.append(MAIN)
with tempfile.TemporaryDirectory() as temp:
    path, binary = Path(temp) / 'test.c', Path(temp) / 'test'
    path.write_text('\n'.join(code))
    subprocess.run([options.cc, '-std=gnu11', '-fms-extensions', '-w', '-Werror=implicit-function-declaration', '-fno-strict-aliasing', '-o', str(binary), str(path)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
