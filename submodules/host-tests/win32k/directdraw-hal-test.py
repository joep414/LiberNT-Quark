# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     ddraw.dll draws on video memory through the win32k DirectDraw services of an XDDM display
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
import importlib.util
from pathlib import Path
import re
import subprocess
import tempfile

HAL_HEADERS = ('windef.h', 'winbase.h', 'wingdi.h', 'winuser.h', 'winternl.h', 'winddi.h', 'd3dnthal.h', 'd3dkmthk.h',
               'prntfont.h', 'ntgdityp.h', 'psdk/ntgdi.h')

USER_HEADER = r'''
#pragma once
#include <assert.h>
#define InterlockedIncrement(p) __sync_add_and_fetch(p, 1)
#define InterlockedDecrement(p) __sync_sub_and_fetch(p, 1)
typedef enum { D3DDDIFMT_R8G8B8 = 20, D3DDDIFMT_X8R8G8B8 = 22, D3DDDIFMT_R5G6B5 = 23, D3DDDIFMT_X1R5G5B5 = 24, D3DDDIFMT_P8 = 41 } D3DDDIFORMAT;
typedef struct { VOID *pMemory; D3DDDIFORMAT Format; UINT Width, Height, Pitch; HDC hDeviceDc; PALETTEENTRY *pColorTable; HDC hDc; HANDLE hBitmap; } D3DKMT_CREATEDCFROMMEMORY;
typedef struct { HDC hDc; HANDLE hBitmap; } D3DKMT_DESTROYDCFROMMEMORY;
static int cSleeps, cMemoryDcs, cDeviceDcs, cGdiFlush, bMemoryDcFails;
static D3DKMT_CREATEDCFROMMEMORY LastDc;
static BOOL bWow64;
#define GetCurrentProcess() ((HANDLE)(LONG_PTR)-1)
static BOOL IsWow64Process(HANDLE h, BOOL *pb) { *pb = bWow64; return TRUE; }
static void Sleep(DWORD ms) { cSleeps++; }
static void GdiFlush(void) { cGdiFlush++; }
static HDC CreateCompatibleDC(HDC h) { cDeviceDcs++; return (HDC)0x10; }
static BOOL DeleteDC(HDC h) { ASSERT(h == (HDC)0x10); cDeviceDcs--; return TRUE; }
static NTSTATUS D3DKMTCreateDCFromMemory(D3DKMT_CREATEDCFROMMEMORY *p)
{
    if (bMemoryDcFails) return -1;
    cMemoryDcs++; p->hDc = (HDC)0x20; p->hBitmap = (HANDLE)0x30; LastDc = *p;
    return 0;
}
static NTSTATUS D3DKMTDestroyDCFromMemory(const D3DKMT_DESTROYDCFROMMEMORY *p)
{
    ASSERT(p->hDc == (HDC)0x20 && p->hBitmap == (HANDLE)0x30);
    cMemoryDcs--;
    return 0;
}
'''

DRIVER_BLT = r'''
#define SRCCOPY 0xCC0020
static BYTE VideoMemory[(600 + HEAP_LINES) * PITCH] __attribute__((aligned(4096)));
static DWORD dwTestCaps, dwTestFxCaps, dwTestBits, cBusy, bRefuseBlt;
static DDPIXELFORMAT TestFormat(DWORD dwBits)
{
    DDPIXELFORMAT f = { sizeof(f), DDPF_RGB, 0, {dwBits} };
    switch (dwBits)
    {
        case 8: f.dwFlags |= DDPF_PALETTEINDEXED8; break;
        case 15: f.dwRGBBitCount = 16; f.dwRBitMask = 0x7c00; f.dwGBitMask = 0x3e0; f.dwBBitMask = 0x1f; break;
        case 16: f.dwRBitMask = 0xf800; f.dwGBitMask = 0x7e0; f.dwBBitMask = 0x1f; break;
        default: f.dwRBitMask = 0xff0000; f.dwGBitMask = 0xff00; f.dwBBitMask = 0xff; break;
    }
    return f;
}
static DWORD GetPixelAt(const BYTE *p)
{
    DWORD dw = 0;
    memcpy(&dw, p, (dwTestBits + 1) / 8);
    return dw;
}
static BYTE *pjPixel(PDD_SURFACE_LOCAL p, LONG x, LONG y)
{
    ASSERT(x >= 0 && y >= 0 && x < p->lpGbl->wWidth && y < p->lpGbl->wHeight);
    return VideoMemory + p->lpGbl->fpVidMem + y * p->lpGbl->lPitch + x * ((dwTestBits + 1) / 8);
}
static DWORD DrvBlt(PDD_BLTDATA p)
{
    LONG x, y, w = p->rDest.right - p->rDest.left, h = p->rDest.bottom - p->rDest.top;
    DWORD dw;

    DRIVER_DD(p);
    Drv.dwBltFlags = p->dwFlags; Drv.ckSrc = p->bltFX.ddckSrcColorkey;
    if (bRefuseBlt) return DDHAL_DRIVER_NOTHANDLED;
    p->ddRVal = DD_OK;
    if (cBusy) { cBusy--; p->ddRVal = DDERR_WASSTILLDRAWING; return DDHAL_DRIVER_HANDLED; }
    Drv.cBlt++;
    for (y = 0; y < h; y++)
        for (x = 0; x < w; x++)
        {
            if (p->dwFlags & DDBLT_COLORFILL) { memcpy(pjPixel(p->lpDDDestSurface, p->rDest.left + x, p->rDest.top + y), &p->bltFX.dwFillColor, (dwTestBits + 1) / 8); continue; }
            ASSERT((p->dwFlags & DDBLT_ROP) && p->bltFX.dwROP == SRCCOPY);
            dw = GetPixelAt(pjPixel(p->lpDDSrcSurface, p->rSrc.left + x * (p->rSrc.right - p->rSrc.left) / w,
                                    p->rSrc.top + y * (p->rSrc.bottom - p->rSrc.top) / h));
            if (!(p->dwFlags & DDBLT_KEYSRCOVERRIDE) || dw != p->bltFX.ddckSrcColorkey.dwColorSpaceLowValue)
                memcpy(pjPixel(p->lpDDDestSurface, p->rDest.left + x, p->rDest.top + y), &dw, (dwTestBits + 1) / 8);
        }
    return DDHAL_DRIVER_HANDLED;
}
'''

TEST = r'''
static const DDPIXELFORMAT Rgb32 = { sizeof(DDPIXELFORMAT), DDPF_RGB, 0, {32}, {0xff0000}, {0xff00}, {0xff}, {0} };
#define FULL_FX (DDFXCAPS_BLTSTRETCHX | DDFXCAPS_BLTSTRETCHY | DDFXCAPS_BLTSHRINKX | DDFXCAPS_BLTSHRINKY)
static RECT R(LONG l, LONG t, LONG r, LONG b) { RECT rc = { l, t, r, b }; return rc; }
static struct ddraw_hal *OpenDepth(DWORD dwBits, DWORD dwCaps, DWORD dwFx)
{
    memset(VideoMemory, 0, sizeof(VideoMemory));
    cSleeps = cBusy = bRefuseBlt = cGdiFlush = bMemoryDcFails = 0;
    dwTestCaps = dwCaps | DDCAPS_3D | DDCAPS_OVERLAY; dwTestFxCaps = dwFx; dwTestBits = dwBits;
    Start();
    return ddraw_hal_create((HDC)&Screen);
}
static struct ddraw_hal *Open(DWORD dwCaps, DWORD dwFx) { return OpenDepth(32, dwCaps, dwFx); }
static void ChangeMode(DWORD dwBits)
{
    Lose();
    DDRAW_vDetachDevice(&Pdev);
    dwTestBits = dwBits;
    DDRAW_vAttachDevice(&Pdev);
}
static DWORD Pixel(struct ddraw_hal_surface *s, LONG x, LONG y)
{
    RECT rc = R(x, y, x + 1, y + 1);
    void *pv;
    DWORD dw = 0xdead;
    if (ddraw_hal_surface_lock(s, &rc, DDLOCK_READONLY, &pv) == DD_OK) { dw = GetPixelAt(pv); ddraw_hal_surface_unlock(s); }
    return dw;
}
static struct ddraw_hal_surface *Off(struct ddraw_hal *hal, DWORD cx, DWORD cy)
{
    struct ddraw_hal_surface *s = NULL;
    ddraw_hal_create_surfaces(hal, DDSCAPS_OFFSCREENPLAIN, cx, cy, 1, &s);
    return s;
}

static void TestNoHal(void)
{
    struct ddraw_hal *hal;

    Start();
    DDRAW_vDetachDevice(&Pdev);
    Pdev.pfn.GetDirectDrawInfo = NULL;
    DDRAW_vAttachDevice(&Pdev);
    Expect("a WDDM display gives ddraw no HAL", ddraw_hal_create((HDC)&Screen) == NULL);
    Finish("a WDDM display keeps its route");

    bWow64 = TRUE;
    Expect("a 32-bit process on a 64-bit system gets no HAL", Open(DDCAPS_BLT, 0) == NULL);
    bWow64 = FALSE;
    Finish("a 32-bit process keeps its route");

    hal = Open(DDCAPS_BLT, 0);
    Expect("an XDDM display gives ddraw a HAL", hal && hal->usable && hal->width == 800 && hal->height == 600);
    Expect("3D and overlays are not offered", hal->caps == DDCAPS_BLT);
    Expect("the display format is supported", ddraw_hal_supports(hal, &Rgb32, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16));
    Expect("system memory, textures and depth buffers keep their route",
           !ddraw_hal_supports(hal, &Rgb32, DDSCAPS_SYSTEMMEMORY, 0, 64, 16) && !ddraw_hal_supports(hal, &Rgb32, DDSCAPS_TEXTURE, 0, 64, 16) &&
           !ddraw_hal_supports(hal, &Rgb32, DDSCAPS_ZBUFFER, 0, 64, 16) && !ddraw_hal_supports(hal, &Rgb32, DDSCAPS_3DDEVICE, 0, 64, 16));
    {
        DDPIXELFORMAT f = Rgb32;
        f.dwRGBBitCount = 16;
        Expect("another format keeps its route", !ddraw_hal_supports(hal, &f, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16));
    }
    Expect("a primary covers the display", ddraw_hal_supports(hal, &Rgb32, DDSCAPS_PRIMARYSURFACE, 0, 800, 600) &&
           !ddraw_hal_supports(hal, &Rgb32, DDSCAPS_PRIMARYSURFACE, 0, 640, 480));
    ddraw_hal_decref(hal);
    Finish("a HAL leaves nothing behind");
}

static void TestDraw(void)
{
    struct ddraw_hal *hal = Open(DDCAPS_BLT | DDCAPS_BLTCOLORFILL | DDCAPS_COLORKEY | DDCAPS_BLTSTRETCH, FULL_FX);
    struct ddraw_hal_surface *a = Off(hal, 64, 16), *b = Off(hal, 64, 16);
    RECT all = R(0, 0, 64, 16), part = R(8, 4, 16, 8), big = R(0, 0, 16, 8);
    DWORD key = 0x00ff00;
    void *pv;

    Expect("surfaces live in video memory", a && b && a->pitch > 0 && (a->caps & DDSCAPS_VIDEOMEMORY));
    Expect("the driver fills", ddraw_hal_surface_fill(a, &part, 0x123456, TRUE) == DD_OK && Drv.cBlt == 1 && !Drv.cLock &&
           Pixel(a, 8, 4) == 0x123456 && Pixel(a, 7, 4) == 0 && Pixel(a, 16, 7) == 0 && Pixel(a, 15, 7) == 0x123456);
    Expect("the driver copies", ddraw_hal_surface_copy(b, &all, a, &all, NULL, TRUE) == DD_OK && Drv.cBlt == 2 && Pixel(b, 9, 5) == 0x123456);
    ddraw_hal_surface_fill(a, &all, key, TRUE);
    ddraw_hal_surface_fill(a, &part, 0x42, TRUE);
    Expect("the driver keeps keyed pixels", ddraw_hal_surface_copy(b, &all, a, &all, &key, TRUE) == DD_OK &&
           (Drv.dwBltFlags & DDBLT_KEYSRCOVERRIDE) && Pixel(b, 0, 0) == 0 && Pixel(b, 8, 4) == 0x42);
    Expect("the driver stretches", ddraw_hal_surface_copy(b, &big, a, &part, NULL, TRUE) == DD_OK && Pixel(b, 15, 7) == 0x42);
    Expect("an overlapping stretch is not sent to the driver", ddraw_hal_surface_copy(a, &big, a, &part, NULL, TRUE) == DDERR_UNSUPPORTED);
    cBusy = 3;
    Expect("a busy driver is waited for", ddraw_hal_surface_fill(a, &all, 1, TRUE) == DD_OK && cSleeps == 3);
    cBusy = 1;
    Expect("a caller can refuse to wait", ddraw_hal_surface_fill(a, &all, 2, FALSE) == DDERR_WASSTILLDRAWING && Pixel(a, 0, 0) == 1);
    bRefuseBlt = 1;
    Expect("a refused copy is reported", ddraw_hal_surface_copy(b, &all, a, &all, NULL, TRUE) == DDERR_UNSUPPORTED);
    Expect("a refused fill is drawn by the processor", ddraw_hal_surface_fill(a, &part, 0x77, TRUE) == DD_OK &&
           Pixel(a, 8, 4) == 0x77 && Pixel(a, 15, 7) == 0x77 && Pixel(a, 16, 7) == 1 && Pixel(a, 8, 8) == 1);
    bRefuseBlt = 0;
    Expect("a locked surface is busy", ddraw_hal_surface_lock(a, NULL, 0, &pv) == DD_OK && pv &&
           ddraw_hal_surface_lock(a, NULL, 0, &pv) == DDERR_SURFACEBUSY && !pv && ddraw_hal_surface_fill(a, &all, 1, TRUE) == DDERR_SURFACEBUSY &&
           ddraw_hal_surface_copy(b, &all, a, &all, NULL, TRUE) == DDERR_SURFACEBUSY);
    Expect("one lock takes one unlock", ddraw_hal_surface_unlock(a) == DD_OK && ddraw_hal_surface_unlock(a) == DDERR_NOTLOCKED);
    part.right = 65;
    Expect("a rectangle outside the surface is refused", ddraw_hal_surface_fill(a, &part, 1, TRUE) == DDERR_INVALIDRECT);
    ddraw_hal_surface_destroy(a);
    ddraw_hal_decref(hal);
    ddraw_hal_surface_destroy(b);
    Finish("a surface outlives the DirectDraw object");

    hal = Open(DDCAPS_BLT, 0);
    a = Off(hal, 64, 16); b = Off(hal, 64, 16);
    part = R(8, 4, 16, 8);
    Expect("operations the driver does not offer never reach it", ddraw_hal_surface_copy(b, &all, a, &all, &key, TRUE) == DDERR_UNSUPPORTED &&
           ddraw_hal_surface_copy(b, &all, a, &part, NULL, TRUE) == DDERR_UNSUPPORTED && ddraw_hal_surface_fill(a, &all, 5, TRUE) == DD_OK &&
           !Drv.cBlt && Pixel(a, 63, 15) == 5);
    ddraw_hal_surface_destroy(a); ddraw_hal_surface_destroy(b); ddraw_hal_decref(hal);
    Finish("a simple driver leaves nothing behind");
}

static void TestDepth(DWORD dwBits, D3DDDIFORMAT DcFormat)
{
    static char sz[160];
#define DEPTH(what) (snprintf(sz, sizeof(sz), "%u bpp: %s", (unsigned)dwBits, what), sz)
    struct ddraw_hal *hal = OpenDepth(dwBits, DDCAPS_BLT | DDCAPS_BLTCOLORFILL | DDCAPS_COLORKEY, 0);
    DWORD cj = (dwBits + 1) / 8, dwMax = cj == 4 ? ~0u : (1u << cj * 8) - 1, x;
    DWORD a1 = 0x1234a5a7 & dwMax, a2 = 0x0055c35b & dwMax, key = 0x00fe81e3 & (dwBits == 15 ? 0x7fff : dwMax), used = dwBits == 15 ? 0x7fff : dwBits == 32 ? 0xffffff : dwMax;
    DDPIXELFORMAT f = TestFormat(dwBits), g = f;
    struct ddraw_hal_surface *a = Off(hal, 64, 16), *b = Off(hal, 64, 16), *c[2];
    RECT all = R(0, 0, 64, 16), part = R(5, 4, 12, 6);
    BYTE System[2][7 * 4], Read[2][7 * 4];
    HDC dc;

    Expect(DEPTH("the display format is supported"), ddraw_hal_supports(hal, &f, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16) &&
           ddraw_hal_supports(hal, &f, DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP | DDSCAPS_COMPLEX, 0, 800, 600));
    g.dwRGBBitCount = dwBits == 32 ? 24 : 32; g.dwFlags = DDPF_RGB;
    Expect(DEPTH("another depth keeps its route"), !ddraw_hal_supports(hal, &g, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16));
    Expect(DEPTH("the driver fills"), ddraw_hal_surface_fill(a, &part, a1, TRUE) == DD_OK && Drv.cBlt == 1 && Pixel(a, 5, 4) == a1 && Pixel(a, 11, 5) == a1 &&
           Pixel(a, 4, 4) == 0 && Pixel(a, 12, 5) == 0);
    ddraw_hal_surface_fill(b, &all, a2, TRUE);
    x = 0;
    Expect(DEPTH("the driver copies with a key"), ddraw_hal_surface_copy(b, &all, a, &all, &x, TRUE) == DD_OK && Drv.cBlt == 3 && Pixel(b, 5, 4) == a1 && Pixel(b, 4, 4) == a2);
    bRefuseBlt = 1;
    Expect(DEPTH("the processor fills"), ddraw_hal_surface_fill(a, &part, a2, TRUE) == DD_OK && Pixel(a, 5, 4) == a2 && Pixel(a, 11, 5) == a2 &&
           Pixel(a, 4, 4) == 0 && Pixel(a, 12, 4) == 0 && Pixel(a, 5, 6) == 0);
    bRefuseBlt = 0;
    for (x = 0; x < 14; x++) memcpy(&System[x / 7][x % 7 * cj], x % 3 == 1 ? &key : &a1, cj);
    Expect(DEPTH("an upload skips its key"), ddraw_hal_surface_write(a, &part, System, sizeof(System[0]), &key, FALSE) == DD_OK &&
           Pixel(a, 5, 4) == a1 && Pixel(a, 6, 4) == a2 && Pixel(a, 7, 4) == a1 && Pixel(a, 11, 5) == a2 && Pixel(a, 12, 5) == 0);
    x = key | (dwMax & ~used);
    memcpy(&System[0][0], &x, cj);
    ddraw_hal_surface_fill(a, &part, a2, TRUE);
    ddraw_hal_surface_write(a, &part, System, sizeof(System[0]), &key, FALSE);
    Expect(DEPTH("a key ignores unused bits"), Pixel(a, 5, 4) == a2);
    ddraw_hal_surface_write(a, &part, System, sizeof(System[0]), NULL, FALSE);
    memset(Read, 0xee, sizeof(Read));
    Expect(DEPTH("a download is exact"), ddraw_hal_surface_read(a, &part, Read, sizeof(Read[0])) == DD_OK && !memcmp(Read[0], System[0], 7 * cj) &&
           !memcmp(Read[1], System[1], 7 * cj) && (cj == 4 || Read[0][7 * cj] == 0xee));
    Expect(DEPTH("a DC has the depth of the display"), ddraw_hal_surface_get_dc(a, &dc) == DD_OK && LastDc.Format == DcFormat && LastDc.Pitch == a->pitch &&
           ddraw_hal_surface_release_dc(a) == DD_OK);
    ddraw_hal_surface_destroy(a); ddraw_hal_surface_destroy(b);
    Expect(DEPTH("a chain flips"), ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP | DDSCAPS_COMPLEX, 800, 600, 2, c) == DD_OK &&
           ddraw_hal_surface_flip(c[0], c[1], 0, TRUE) == DD_OK && hal->visible == c[1]->handle);
    Lose();
    Expect(DEPTH("a chain is restored"), ddraw_hal_restore_surfaces(c, 2) == DD_OK);
    ddraw_hal_surface_destroy(c[1]); ddraw_hal_surface_destroy(c[0]); ddraw_hal_decref(hal);
    Finish(DEPTH("nothing is left behind"));
}

static void TestIndexedFlags(void)
{
    struct ddraw_hal *hal = OpenDepth(8, DDCAPS_BLT, 0);
    DDPIXELFORMAT f = TestFormat(8);

    hal->format.dwRBitMask = 0xe0; hal->format.dwGBitMask = 0x1c; hal->format.dwBBitMask = 3;
    Expect("masks mean nothing in a palette-indexed format", ddraw_hal_supports(hal, &f, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16));
    f.dwFlags = DDPF_PALETTEINDEXED8;
    Expect("a palette-indexed format needs no RGB flag", ddraw_hal_supports(hal, &f, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16));
    f.dwFlags = DDPF_RGB;
    Expect("8 bit RGB is not palette-indexed", !ddraw_hal_supports(hal, &f, DDSCAPS_OFFSCREENPLAIN, 0, 64, 16));
    ddraw_hal_decref(hal);
    Finish("palette-indexed formats leave nothing behind");
}

static void TestTransfer(void)
{
    struct ddraw_hal *hal = Open(DDCAPS_BLT | DDCAPS_BLTCOLORFILL, 0);
    struct ddraw_hal_surface *a = Off(hal, 64, 16), *b = Off(hal, 64, 16), *p;
    RECT all = R(0, 0, 64, 16), part = R(8, 4, 12, 6), other = R(20, 4, 24, 6);
    DWORD System[8] = { 0xff000001, 9, 3, 9, 5, 6, 7, 8 }, Read[64 * 16], key = 9;
    void *pv;

    ddraw_hal_surface_fill(a, &all, 0xaa, TRUE);
    Expect("keyed pixels are skipped on upload", ddraw_hal_surface_write(a, &part, System, 16, &key, FALSE) == DD_OK &&
           Pixel(a, 8, 4) == 0xff000001 && Pixel(a, 9, 4) == 0xaa && Pixel(a, 10, 4) == 3 && Pixel(a, 11, 4) == 0xaa && Pixel(a, 11, 5) == 8);
    ddraw_hal_surface_write(a, &part, System, 16, NULL, FALSE);
    Expect("an opaque upload covers the rectangle only", Pixel(a, 9, 4) == 9 && Pixel(a, 12, 4) == 0xaa && Pixel(a, 8, 6) == 0xaa);
    Expect("a fresh surface has no system copy", !ddraw_hal_surface_is_cached(a, &part));
    Expect("a download is exact", ddraw_hal_surface_read(a, &all, Read, 256) == DD_OK && Read[4 * 64 + 9] == 9 && Read[63] == 0xaa);
    Expect("a download is remembered", ddraw_hal_surface_is_cached(a, &all) && ddraw_hal_surface_is_cached(a, &part));
    ddraw_hal_surface_lock(a, NULL, DDLOCK_READONLY, &pv); ddraw_hal_surface_unlock(a);
    Expect("a read-only lock keeps the copy", ddraw_hal_surface_is_cached(a, &all));
    ddraw_hal_surface_lock(a, &part, 0, &pv); ddraw_hal_surface_unlock(a);
    Expect("a write lock drops the copy", !ddraw_hal_surface_is_cached(a, &part));
    ddraw_hal_surface_read(a, &part, Read, 256);
    Expect("only the downloaded part is remembered", ddraw_hal_surface_is_cached(a, &part) && !ddraw_hal_surface_is_cached(a, &all));
    ddraw_hal_surface_fill(a, &other, 1, TRUE);
    Expect("a fill elsewhere keeps the copy", ddraw_hal_surface_is_cached(a, &part));
    ddraw_hal_surface_fill(a, &part, 1, TRUE);
    Expect("a fill over it drops the copy", !ddraw_hal_surface_is_cached(a, &part));
    ddraw_hal_surface_read(a, &part, Read, 256);
    ddraw_hal_surface_copy(a, &part, b, &part, NULL, TRUE);
    Expect("a copy over it drops the copy", !ddraw_hal_surface_is_cached(a, &part));
    ddraw_hal_surface_write(a, &part, System, 16, NULL, TRUE);
    Expect("writing the system copy back keeps it", ddraw_hal_surface_is_cached(a, &part));
    ddraw_hal_surface_write(a, &part, System, 16, NULL, FALSE);
    Expect("an upload from elsewhere drops the copy", !ddraw_hal_surface_is_cached(a, &part));

    ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE, 800, 600, 1, &p);
    ddraw_hal_surface_read(p, &part, Read, 256);
    Expect("the desktop is never remembered", !ddraw_hal_surface_is_cached(p, &part));
    ddraw_hal_surface_write(p, &part, System, 16, NULL, TRUE);
    Expect("not even after an upload", !ddraw_hal_surface_is_cached(p, &part) && Pixel(p, 8, 4) == 0xff000001);
    ddraw_hal_surface_destroy(p); ddraw_hal_surface_destroy(a); ddraw_hal_surface_destroy(b); ddraw_hal_decref(hal);
    Finish("transfers leave nothing behind");
}

static void TestFlipping(void)
{
    struct ddraw_hal *hal = Open(DDCAPS_BLT, 0);
    struct ddraw_hal_surface *c[3], *x = NULL;
    HANDLE hOld;

    Expect("a chain is created at once", ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP | DDSCAPS_COMPLEX | DDSCAPS_FRONTBUFFER,
           800, 600, 2, c) == DD_OK && hal->gdi == c[0]->handle && hal->visible == c[0]->handle);
    Expect("only the front is the primary", (c[0]->caps & DDSCAPS_PRIMARYSURFACE) && !(c[1]->caps & (DDSCAPS_PRIMARYSURFACE | DDSCAPS_FRONTBUFFER)) &&
           (c[1]->caps & DDSCAPS_BACKBUFFER));
    Expect("the driver sees the ring", ((PDDSURFOBJ)gpDdHandles[(ULONG_PTR)c[1]->handle & DDHANDLE_INDEX_MASK].pObject)->ddLocal.lpAttachList != NULL);
    Expect("there is one primary", ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE, 800, 600, 1, &x) == DDERR_PRIMARYSURFACEALREADYEXISTS && !x);
    ddraw_hal_set_exclusive(hal, TRUE); ddraw_hal_set_exclusive(hal, TRUE);
    Expect("exclusive mode is entered once", Drv.cExclusive == 1);
    Drv.cStillDrawing = 2;
    Expect("a flip waits and shows the back buffer", ddraw_hal_surface_flip(c[0], c[1], DDFLIP_WAIT, TRUE) == DD_OK && cSleeps == 2 &&
           hal->visible == c[1]->handle && Pdev.pDirectDraw->pVisible && Drv.cToGdi == 1);
    Drv.cStillDrawing = 1;
    Expect("a flip can refuse to wait", ddraw_hal_surface_flip(c[1], c[0], 0, FALSE) == DDERR_WASSTILLDRAWING && hal->visible == c[1]->handle);
    ddraw_hal_show_gdi(hal);
    Expect("deactivation shows the desktop", hal->visible == c[0]->handle && !Pdev.pDirectDraw->pVisible);
    ddraw_hal_show_gdi(hal);
    Expect("the desktop is shown once", Drv.cFlip == 2);

    ddraw_hal_surface_flip(c[0], c[1], 0, TRUE);
    hOld = c[1]->handle;
    Lose();
    Expect("a mode change loses the chain", ddraw_hal_surface_lost(c[0]) && ddraw_hal_surface_lost(c[1]) &&
           ddraw_hal_surface_flip(c[0], c[1], 0, TRUE) == DDERR_SURFACELOST);
    Expect("the chain is restored with its handles", ddraw_hal_refresh(hal) && hal->visible == c[0]->handle &&
           ddraw_hal_restore_surfaces(c, 2) == DD_OK && c[1]->handle == hOld && !ddraw_hal_surface_lost(c[0]) && !ddraw_hal_surface_lost(c[1]));
    Expect("exclusive mode is entered again", Drv.cExclusive == 1);
    Expect("the restored chain flips", ddraw_hal_surface_flip(c[0], c[1], 0, TRUE) == DD_OK);
    ChangeMode(16);
    Expect("another mode is the wrong mode", ddraw_hal_restore_surfaces(c, 2) == DDERR_WRONGMODE);
    ChangeMode(32);
    Expect("the old mode restores it", ddraw_hal_restore_surfaces(c, 2) == DD_OK);
    ddraw_hal_surface_flip(c[0], c[1], 0, TRUE);
    ddraw_hal_surface_destroy(c[1]);
    Expect("destroying the visible surface shows the desktop", hal->visible == c[0]->handle && !Pdev.pDirectDraw->pVisible);
    ddraw_hal_surface_destroy(c[0]);
    Expect("the next primary can be created", !hal->gdi && ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE, 800, 600, 1, &x) == DD_OK);
    ddraw_hal_surface_destroy(x);
    ddraw_hal_set_exclusive(hal, FALSE);
    ddraw_hal_decref(hal);
    Finish("flipping leaves nothing behind");

    hal = Open(DDCAPS_BLT, 0);
    Expect("a chain that does not fit is not created", ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP, 800, 600, 3, c) ==
           DDERR_OUTOFVIDEOMEMORY && !c[0] && !c[1] && !c[2] && !hal->gdi && hal->refcount == 1);
    ddraw_hal_decref(hal);
    Finish("a failed chain leaves nothing behind");
}

static void TestServices(void)
{
    struct ddraw_hal *hal = Open(DDCAPS_BLT, 0);
    struct ddraw_hal_surface *a = Off(hal, 64, 16);
    DWORD dwTotal = 0, dwFree = 0, dwLine;
    BOOL bVb = FALSE;
    HRESULT hr;
    HDC dc;

    Expect("free video memory is reported", ddraw_hal_available_memory(hal, 0, &dwTotal, &dwFree) && dwTotal && dwFree && dwFree < dwTotal);
    Expect("vertical blank is reported", ddraw_hal_wait_vertical_blank(hal, DDWAITVB_I_TESTVB, &bVb) && bVb);
    Expect("a driver without a scan line says so", !ddraw_hal_scan_line(hal, &dwLine, &hr));
    Expect("an idle surface can be drawn", ddraw_hal_surface_status(a, FALSE, DDGBS_CANBLT) == DD_OK && ddraw_hal_surface_status(a, TRUE, DDGFS_CANFLIP) == DD_OK);
    Expect("a DC draws on video memory", ddraw_hal_surface_get_dc(a, &dc) == DD_OK && dc && LastDc.Format == D3DDDIFMT_X8R8G8B8 &&
           LastDc.Width == 64 && LastDc.Height == 16 && LastDc.Pitch == a->pitch && (BYTE *)LastDc.pMemory > VideoMemory && a->locked);
    Expect("a surface has one DC", ddraw_hal_surface_get_dc(a, &dc) == DDERR_DCALREADYCREATED);
    Expect("releasing the DC flushes and unlocks", ddraw_hal_surface_release_dc(a) == DD_OK && cGdiFlush == 1 && !a->locked && !cMemoryDcs &&
           ddraw_hal_surface_release_dc(a) == DDERR_NODC);
    bMemoryDcFails = 1;
    Expect("a refused DC unlocks the surface", ddraw_hal_surface_get_dc(a, &dc) == DDERR_CANTCREATEDC && !dc && !a->locked);
    bMemoryDcFails = 0;
    ddraw_hal_surface_get_dc(a, &dc);
    ddraw_hal_surface_destroy(a);
    Expect("destroying a surface releases its DC", !cMemoryDcs && !cDeviceDcs);
    ddraw_hal_decref(hal);
    Finish("services leave nothing behind");
}

#define FIXME(...) ((void)0)
#define SUCCEEDED(hr) ((HRESULT)(hr) >= 0)
#define FAILED(hr) ((HRESULT)(hr) < 0)
#define DDRAW_SURFACE_READ 1
#define DDRAW_SURFACE_RW 3
typedef struct { void *lpVtbl; } IDirectDrawSurface;
enum wined3d_texture_filter_type { WINED3D_TEXF_POINT };
enum { DDRAW_DEVICE_STATE_OK, DDRAW_DEVICE_STATE_LOST };
struct wined3d_texture { DWORD *Bits; DWORD cx, cy; int cMapped; };
struct wined3d_device_context { int cBlt; };
struct wined3d_map_desc { UINT row_pitch, slice_pitch; void *data; };
struct wined3d_box { UINT left, top, right, bottom, front, back; };
struct wined3d_color_key { DWORD color_space_low_value, color_space_high_value; };
struct wined3d_blt_fx { DWORD fx; struct wined3d_color_key dst_color_key, src_color_key; };
struct ddraw { struct wined3d_device_context *immediate_context; LONG device_state; struct ddraw_surface *primary; struct wined3d_texture *gdi_surface; };
struct ddraw_palette { int Unused; };
struct ddraw_surface
{
    struct ddraw_palette *palette;
    IDirectDrawSurface IDirectDrawSurface_iface;
    struct ddraw *ddraw;
    struct wined3d_texture *wined3d_texture;
    unsigned int sub_resource_idx;
    struct ddraw_surface *complex_array[1];
    unsigned int is_lost;
    DDSURFACEDESC2 surface_desc;
    struct ddraw_hal_surface *hal;
};
#define impl_from_IDirectDrawSurface(p) CONTAINING_RECORD(p, struct ddraw_surface, IDirectDrawSurface_iface)
#define ddraw_surface_get_default_texture(s, f) ((s)->wined3d_texture)
#define ddraw_surface_get_any_texture(s, f) ((s)->wined3d_texture)
#define wined3d_texture_get_resource(t) (t)
static void SetRect(RECT *p, LONG l, LONG t, LONG r, LONG b) { *p = R(l, t, r, b); }
static void SetRectEmpty(RECT *p) { *p = R(0, 0, 0, 0); }
static void wined3d_box_set(struct wined3d_box *p, UINT l, UINT t, UINT r, UINT b, UINT f, UINT k) { *p = (struct wined3d_box){ l, t, r, b, f, k }; }
static HRESULT wined3d_resource_map(struct wined3d_texture *t, UINT i, struct wined3d_map_desc *d, const struct wined3d_box *b, DWORD f)
{
    ASSERT(!t->cMapped && b->right <= t->cx && b->bottom <= t->cy);
    t->cMapped++; d->row_pitch = t->cx * 4; d->data = t->Bits + b->top * t->cx + b->left;
    return DD_OK;
}
static HRESULT wined3d_resource_unmap(struct wined3d_texture *t, UINT i) { ASSERT(t->cMapped == 1); t->cMapped--; return DD_OK; }
static HRESULT wined3d_device_context_blt(struct wined3d_device_context *c, struct wined3d_texture *d, UINT i, const RECT *rd,
                                          struct wined3d_texture *s, UINT j, const RECT *rs, DWORD f, const struct wined3d_blt_fx *fx, int Filter)
{
    LONG x, y, w = rd->right - rd->left, h = rd->bottom - rd->top, sx;
    DWORD dw, *pd;
    c->cBlt++;
    for (y = 0; y < h; y++)
        for (x = 0; x < w; x++)
        {
            sx = fx && (fx->fx & DDBLTFX_MIRRORLEFTRIGHT) ? w - 1 - x : x;
            dw = s->Bits[(rs->top + y * (rs->bottom - rs->top) / h) * s->cx + rs->left + sx * (rs->right - rs->left) / w];
            pd = &d->Bits[(rd->top + y) * d->cx + rd->left + x];
            if ((f & DDBLT_KEYDESTOVERRIDE) && *pd != fx->dst_color_key.color_space_low_value) continue;
            if ((f & DDBLT_KEYSRCOVERRIDE) && dw == fx->src_color_key.color_space_low_value) continue;
            *pd = dw;
        }
    return DD_OK;
}
static int cChainRefs;
static HRESULT ddraw_surface1_GetAttachedSurface(IDirectDrawSurface *p, DDSCAPS *pc, IDirectDrawSurface **pp)
{
    struct ddraw_surface *s = impl_from_IDirectDrawSurface(p);
    if (!s->complex_array[0]) return DDERR_NOTFOUND;
    *pp = &s->complex_array[0]->IDirectDrawSurface_iface; cChainRefs++;
    return DD_OK;
}
static ULONG ddraw_surface1_Release(IDirectDrawSurface *p) { return --cChainRefs; }
static HRESULT ddraw_surface_blt(struct ddraw_surface *dst_surface, const RECT *dst_rect,
        struct ddraw_surface *src_surface, const RECT *src_rect, DWORD flags, DWORD fill_colour,
        const struct wined3d_blt_fx *fx, enum wined3d_texture_filter_type filter);
static int cRealized;
static BOOL ddraw_realize_palette(struct ddraw *d, struct ddraw_palette *p) { ASSERT(p && p == d->primary->palette); cRealized++; return TRUE; }
@SURFACE@
static HRESULT ddraw_surface_blt(struct ddraw_surface *d, const RECT *rd, struct ddraw_surface *s, const RECT *rs,
        DWORD f, DWORD c, const struct wined3d_blt_fx *fx, enum wined3d_texture_filter_type t)
{
    return ddraw_surface_hal_blt(d, rd, s, rs, f, c, fx, t);
}

static struct wined3d_device_context Context;
static struct ddraw Ddraw;
static struct ddraw_surface *Surface(DWORD dwCaps, DWORD cx, DWORD cy, struct ddraw_hal_surface *hal)
{
    struct ddraw_surface *s = calloc(1, sizeof(*s));
    s->wined3d_texture = calloc(1, sizeof(*s->wined3d_texture));
    s->wined3d_texture->Bits = calloc(cx * cy, 4); s->wined3d_texture->cx = cx; s->wined3d_texture->cy = cy;
    s->ddraw = &Ddraw; s->hal = hal;
    s->surface_desc.dwWidth = cx; s->surface_desc.dwHeight = cy; s->surface_desc.ddpfPixelFormat = Rgb32;
    s->surface_desc.ddsCaps.dwCaps = dwCaps; s->surface_desc.lPitch = hal ? hal->pitch : cx * 4;
    return s;
}
static void Free(struct ddraw_surface *s)
{
    ASSERT(!s->wined3d_texture->cMapped);
    if (s->hal) ddraw_hal_surface_destroy(s->hal);
    free(s->wined3d_texture->Bits); free(s->wined3d_texture); free(s);
}

static void TestDispatch(void)
{
    struct ddraw_hal *hal = Open(DDCAPS_BLT | DDCAPS_BLTCOLORFILL, 0);
    struct ddraw_surface *v, *w, *m;
    struct wined3d_blt_fx fx = {0};
    RECT all = R(0, 0, 64, 16), half = R(0, 0, 32, 8), out = R(0, 0, 65, 16);
    void *pv;

    Context.cBlt = 0; memset(&Ddraw, 0, sizeof(Ddraw)); Ddraw.immediate_context = &Context;
    v = Surface(DDSCAPS_OFFSCREENPLAIN | DDSCAPS_VIDEOMEMORY, 64, 16, Off(hal, 64, 16));
    w = Surface(DDSCAPS_OFFSCREENPLAIN | DDSCAPS_VIDEOMEMORY, 64, 16, Off(hal, 64, 16));
    m = Surface(DDSCAPS_OFFSCREENPLAIN | DDSCAPS_SYSTEMMEMORY, 64, 16, NULL);
    m->wined3d_texture->Bits[0] = 0x11; m->wined3d_texture->Bits[1] = 0x22; m->wined3d_texture->Bits[63] = 0x33;

    Expect("a system surface is uploaded without emulation", ddraw_surface_blt(v, &all, m, &all, DDBLT_WAIT, 0, NULL, 0) == DD_OK && !Context.cBlt &&
           Pixel(v->hal, 0, 0) == 0x11 && Pixel(v->hal, 63, 0) == 0x33);
    Expect("video to video uses the driver", ddraw_surface_blt(w, &all, v, &all, DDBLT_WAIT, 0, NULL, 0) == DD_OK && !Context.cBlt && Drv.cBlt == 1 && Pixel(w->hal, 1, 0) == 0x22);
    memset(m->wined3d_texture->Bits, 0, 64 * 16 * 4);
    Expect("video to system is emulated from a download", ddraw_surface_blt(m, &all, w, &all, DDBLT_WAIT, 0, NULL, 0) == DD_OK && Context.cBlt == 1 && m->wined3d_texture->Bits[63] == 0x33);
    ddraw_surface_blt(w, &all, NULL, NULL, DDBLT_COLORFILL, 0x44, NULL, 0);
    Expect("a fill uses the driver", Drv.cBlt == 2);
    ddraw_surface_blt(m, &all, w, &all, DDBLT_WAIT, 0, NULL, 0);
    Expect("a stale download is not used", m->wined3d_texture->Bits[63] == 0x44);
    Expect("a stretch the driver lacks is emulated", ddraw_surface_blt(w, &all, v, &half, DDBLT_WAIT, 0, NULL, 0) == DD_OK && Context.cBlt == 3 &&
           Pixel(w->hal, 0, 0) == 0x11 && Pixel(w->hal, 1, 1) == 0x11 && Pixel(w->hal, 2, 0) == 0x22);
    ddraw_surface_blt(w, &all, NULL, NULL, DDBLT_COLORFILL, 0x44, NULL, 0);
    fx.src_color_key.color_space_low_value = 0x11;
    Expect("an emulated key blit keeps what the driver drew", ddraw_surface_blt(w, &half, v, &half, DDBLT_KEYSRCOVERRIDE, 0, &fx, 0) == DD_OK &&
           Pixel(w->hal, 0, 0) == 0x44 && Pixel(w->hal, 1, 0) == 0x22 && Pixel(w->hal, 40, 12) == 0x44);
    v->surface_desc.ddckCKSrcBlt.dwColorSpaceLowValue = 0x22; hal->caps |= DDCAPS_COLORKEY; hal->colour_key_caps = DDCKEYCAPS_SRCBLT;
    Context.cBlt = 0;
    Expect("the key of the surface goes to the driver", ddraw_surface_blt(w, &all, v, &all, DDBLT_KEYSRC, 0, NULL, 0) == DD_OK && !Context.cBlt &&
           Pixel(w->hal, 0, 0) == 0x11 && Pixel(w->hal, 1, 0) == 0x22 && Pixel(w->hal, 40, 12) == 0 && Drv.ckSrc.dwColorSpaceLowValue == 0x22);
    fx.fx = DDBLTFX_MIRRORLEFTRIGHT;
    Expect("a mirrored blit is emulated", ddraw_surface_blt(w, &all, v, &all, DDBLT_DDFX, 0, &fx, 0) == DD_OK && Context.cBlt == 1 && Pixel(w->hal, 63, 0) == 0x11);
    fx.dst_color_key.color_space_low_value = 0x11;
    ddraw_surface_blt(w, &half, NULL, NULL, DDBLT_COLORFILL, 0x99, NULL, 0);
    ddraw_surface_blt(w, &all, m, &all, DDBLT_KEYDESTOVERRIDE, 0, &fx, 0);
    Expect("a destination key reads the destination", Pixel(w->hal, 0, 0) == 0x99 && Pixel(w->hal, 63, 0) == 0x44);
    Expect("a bad rectangle is refused", ddraw_surface_blt(w, &out, v, &all, 0, 0, NULL, 0) == DDERR_INVALIDRECT && ddraw_surface_blt(w, &all, v, &out, 0, 0, NULL, 0) == DDERR_INVALIDRECT);
    ddraw_hal_surface_lock(v->hal, NULL, 0, &pv);
    Context.cBlt = 0;
    Expect("a locked surface is not emulated around", ddraw_surface_blt(m, &all, v, &all, 0, 0, NULL, 0) == DDERR_SURFACEBUSY &&
           ddraw_surface_blt(v, &half, m, &all, 0, 0, NULL, 0) == DDERR_SURFACEBUSY && !Context.cBlt);
    ddraw_hal_surface_unlock(v->hal);
    Ddraw.device_state = DDRAW_DEVICE_STATE_LOST;
    Expect("an inactive application draws nothing", ddraw_surface_blt(v, &all, NULL, NULL, DDBLT_COLORFILL, 1, NULL, 0) == DDERR_SURFACELOST &&
           ddraw_surface_blt(m, &all, v, &all, 0, 0, NULL, 0) == DDERR_SURFACELOST && Pixel(v->hal, 0, 0) == 0x11);
    Ddraw.device_state = DDRAW_DEVICE_STATE_OK;
    v->is_lost = 1;
    Expect("a lost surface is not drawn or read", ddraw_surface_blt(v, &all, NULL, NULL, DDBLT_COLORFILL, 1, NULL, 0) == DDERR_SURFACELOST &&
           ddraw_surface_blt(m, &all, v, &all, 0, 0, NULL, 0) == DDERR_SURFACELOST && Pixel(v->hal, 0, 0) == 0x11);
    v->is_lost = 0;
    ddraw_surface_blt(m, &all, v, &all, 0, 0, NULL, 0);
    v->wined3d_texture->Bits[0] = 0x77;
    ddraw_surface_blt(m, &all, v, &all, 0, 0, NULL, 0);
    Expect("a current download is not repeated", m->wined3d_texture->Bits[0] == 0x77);
    Context.cBlt = 0;
    m->surface_desc.ddpfPixelFormat.dwRBitMask ^= 0x1000000; ddraw_surface_blt(v, &all, m, &all, 0, 0, NULL, 0); m->surface_desc.ddpfPixelFormat = Rgb32;
    m->surface_desc.ddpfPixelFormat.dwGBitMask ^= 0x1000000; ddraw_surface_blt(v, &all, m, &all, 0, 0, NULL, 0); m->surface_desc.ddpfPixelFormat = Rgb32;
    m->surface_desc.ddpfPixelFormat.dwBBitMask ^= 0x1000000; ddraw_surface_blt(v, &all, m, &all, 0, 0, NULL, 0); m->surface_desc.ddpfPixelFormat = Rgb32;
    Expect("another channel layout is not uploaded as it is", Context.cBlt == 3);
    Free(v); Free(w); Free(m); ddraw_hal_decref(hal);
    Finish("dispatch leaves nothing behind");
}

static void TestIndexedUpload(void)
{
    struct ddraw_hal *hal = OpenDepth(8, DDCAPS_BLT, 0);
    struct ddraw_surface *v, *m;
    RECT all = R(0, 0, 64, 16);

    Context.cBlt = 0; memset(&Ddraw, 0, sizeof(Ddraw)); Ddraw.immediate_context = &Context;
    v = Surface(DDSCAPS_OFFSCREENPLAIN | DDSCAPS_VIDEOMEMORY, 64, 16, Off(hal, 64, 16));
    m = Surface(DDSCAPS_OFFSCREENPLAIN | DDSCAPS_SYSTEMMEMORY, 64, 16, NULL);
    v->surface_desc.ddpfPixelFormat = m->surface_desc.ddpfPixelFormat = TestFormat(8);
    m->surface_desc.ddpfPixelFormat.dwFlags = DDPF_PALETTEINDEXED8;
    memset(m->wined3d_texture->Bits, 0x5a, 64);
    Expect("palette indexes are uploaded without emulation", ddraw_surface_blt(v, &all, m, &all, DDBLT_WAIT, 0, NULL, 0) == DD_OK && !Context.cBlt &&
           Pixel(v->hal, 0, 0) == 0x5a && Pixel(v->hal, 63, 0) == 0x5a && Pixel(v->hal, 0, 1) == 0);
    Free(v); Free(m); ddraw_hal_decref(hal);
    Finish("an indexed upload leaves nothing behind");
}

static void TestChain(void)
{
    struct ddraw_hal *hal = Open(DDCAPS_BLT | DDCAPS_BLTCOLORFILL, 0);
    struct ddraw_hal_surface *c[2], *front, *back;
    struct ddraw_surface *f, *b, *s;
    RECT px = R(0, 0, 800, 600);
    BOOL bRotate;
    void *pv;

    Context.cBlt = 0; memset(&Ddraw, 0, sizeof(Ddraw)); Ddraw.immediate_context = &Context;
    ddraw_hal_create_surfaces(hal, DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP, 800, 600, 2, c);
    front = c[0]; back = c[1];
    f = Surface(DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP, 800, 600, front); b = Surface(DDSCAPS_FLIP, 800, 600, back);
    s = Surface(DDSCAPS_SYSTEMMEMORY, 800, 600, NULL);
    f->complex_array[0] = b; b->complex_array[0] = f; Ddraw.primary = f; Ddraw.gdi_surface = f->wined3d_texture;
    Expect("a foreign target is not flipped to", ddraw_surface_hal_flip(f, s, 0, &bRotate) == DDERR_NOTFLIPPABLE && !bRotate && !Drv.cFlip);
    Expect("the next surface is the default target", ddraw_surface_hal_flip(f, NULL, 0, &bRotate) == DD_OK && bRotate && hal->visible == back->handle && !cChainRefs);
    f->hal = back; b->hal = front; Ddraw.gdi_surface = b->wined3d_texture;
    ddraw_hal_surface_lock(front, NULL, 0, &pv);
    Expect("a flip that fails rotates nothing", ddraw_surface_hal_flip(f, b, 0, &bRotate) == DDERR_SURFACEBUSY && !bRotate);
    ddraw_hal_surface_unlock(front);
    ddraw_surface_hal_sync_front(f);
    Expect("an up to date front stays", f->hal == back && Ddraw.gdi_surface == b->wined3d_texture);
    ddraw_hal_show_gdi(hal);
    back->cached = px; f->surface_desc.lPitch = b->surface_desc.lPitch = 0;
    ddraw_surface_hal_sync_front(f);
    Expect("surfaces that changed places have their pitch and no download", f->surface_desc.lPitch == front->pitch && b->surface_desc.lPitch == back->pitch &&
           !ddraw_hal_surface_is_cached(front, &px) && !ddraw_hal_surface_is_cached(back, &px));
    Expect("after a deactivation the desktop surface is in front", f->hal == front && b->hal == back && Ddraw.gdi_surface == f->wined3d_texture);

    ddraw_surface_hal_flip(f, b, 0, &bRotate);
    f->hal = back; b->hal = front; Ddraw.gdi_surface = b->wined3d_texture;
    Lose();
    Expect("restoring puts the desktop surface in front", ddraw_surface_hal_restore(f) == DD_OK && f->hal == front && b->hal == back &&
           Ddraw.gdi_surface == f->wined3d_texture && !ddraw_hal_surface_lost(front) && !ddraw_hal_surface_lost(back) && f->surface_desc.lPitch == front->pitch);
    Expect("restoring twice changes nothing", ddraw_surface_hal_restore(b) == DD_OK && f->hal == front);
    Expect("a system surface needs no restoring", ddraw_surface_hal_restore(s) == DD_OK);
    {
        struct ddraw_palette Palette;
        f->palette = &Palette;
        cRealized = 0;
        Expect("restoring the primary realizes its palette", ddraw_surface_hal_restore(f) == DD_OK && cRealized == 1);
        Expect("restoring another surface does not", ddraw_surface_hal_restore(b) == DD_OK && cRealized == 1);
        f->palette = NULL;
    }
    ChangeMode(16);
    Expect("another mode is the wrong mode for the chain", ddraw_surface_hal_restore(f) == DDERR_WRONGMODE);
    ChangeMode(32);
    f->surface_desc.lPitch = b->surface_desc.lPitch = 0;
    ddraw_surface_hal_restore(f);
    Expect("restored surfaces have their pitch", f->surface_desc.lPitch == front->pitch && b->surface_desc.lPitch == back->pitch && front->pitch);

    f->complex_array[0] = s; s->complex_array[0] = f;
    s->wined3d_texture->Bits[0] = 0x55;
    Drv.cFlip = 0;
    Expect("a chain with a system surface is copied", ddraw_surface_hal_flip(f, NULL, 0, &bRotate) == DD_OK && !bRotate && !Drv.cFlip && Pixel(front, 0, 0) == 0x55);
    Free(b); Free(f); Free(s); ddraw_hal_decref(hal);
    Finish("chains leave nothing behind");
}

int main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    TestDispatch();
    TestIndexedUpload();
    TestChain();
    TestNoHal();
    TestDraw();
    TestTransfer();
    TestDepth(32, D3DDDIFMT_X8R8G8B8);
    TestDepth(24, D3DDDIFMT_R8G8B8);
    TestDepth(16, D3DDDIFMT_R5G6B5);
    TestDepth(15, D3DDDIFMT_X1R5G5B5);
    TestIndexedFlags();
    TestFlipping();
    TestServices();
    TestDepth(8, D3DDDIFMT_P8);
    printf("%d cases, %d failures\n", cCases, cFailures);
    return cFailures != 0;
}
'''


def surface_part(source):
    start = source.index('static HRESULT ddraw_surface_hal_flip(')
    flip = source[start:source.index('\n/* FRAPS hooks IDirectDrawSurface::Flip', start)]
    start = source.index('static HRESULT ddraw_surface_hal_map_system(')
    return flip + '\n' + source[start:source.index('static HRESULT ddraw_surface_blt(', start)]


def wined3d_flags(header):
    return ''.join(line + '\n' for line in header.splitlines() if re.match(r'#define WINED3D_(BLT|MAP)_\w+\s+0x', line))


def replace(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def kernel_part(module, kernel_source):
    text = module.TEST[:module.TEST.index('static void TestWddm')].replace('@DDRAW@', str(kernel_source))
    text = replace(text, '#define HEAP_LINES 168', '#define HEAP_LINES 1000')
    start = text.index('static DWORD DrvBlt(')
    end = text.index('static DWORD DrvLock(')
    text = text[:start] + text[end:]
    text = replace(text, 'static DWORD DrvMapMemory(', DRIVER_BLT + '\nstatic DWORD DrvMapMemory(')
    text = replace(text, '0x40000000', '(FLATPTR)VideoMemory', 2)
    text = replace(text, 'DDCAPS_BLT | DDCAPS_3D;', 'dwTestCaps; ph->ddCaps.dwCKeyCaps = DDCKEYCAPS_SRCBLT; ph->ddCaps.dwFXCaps = dwTestFxCaps;')
    start = text.index('ph->vmiData.ddpfDisplay.dwSize')
    end = text.index('ph->vmiData.ddpfDisplay.dwBBitMask = 0xff;') + len('ph->vmiData.ddpfDisplay.dwBBitMask = 0xff;')
    return text[:start] + 'ph->vmiData.ddpfDisplay = TestFormat(dwTestBits);' + text[end:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--cc', required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('directdraw_object', Path(__file__).with_name('directdraw-object-test.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    gdi = (args.root / 'subsystems/win/win32k/gdi').resolve()
    user = (args.root / 'dll/directx/wine/ddraw').resolve()
    psdk = args.root / 'sdk/include/psdk'
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'psdk').mkdir()
        (tmp / 'win32k.h').write_text(module.HEADER)
        for name in ('ddraw.h', 'dvp.h', 'ddrawint.h', 'dmemmgr.h'):
            (tmp / name).write_bytes((psdk / name).read_bytes())
        for name in HAL_HEADERS:
            (tmp / name).write_text('#include "user.h"\n')
        (tmp / 'user.h').write_text(USER_HEADER)
        (tmp / 'test.c').write_text(kernel_part(module, gdi / 'ntgdi/ddraw.c') + f'#include "{user / "hal.c"}"\n' +
                                    wined3d_flags((args.root / 'sdk/include/wine/wined3d.h').read_text()) +
                                    TEST.replace('@SURFACE@', surface_part((user / 'surface.c').read_text())))
        subprocess.run([args.cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-variable', '-Wno-unused-function',
                        '-Wno-missing-braces', '-Wno-unknown-pragmas',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', str(tmp), '-I', str(gdi / 'eng'),
                        str(tmp / 'test.c'), str(gdi / 'eng/ddobj.c'), str(gdi / 'eng/vidmem.c'), '-o', str(tmp / 'test')], check=True)
        subprocess.run([str(tmp / 'test')], check=True)


if __name__ == '__main__':
    main()
