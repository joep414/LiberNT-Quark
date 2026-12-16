# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     DirectDraw system services drive the XDDM display driver and leave WDDM displays alone
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
from pathlib import Path
import subprocess
import tempfile

HEADER = r'''
#pragma once
#include <setjmp.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define _In_
#define _In_opt_
#define _Inout_
#define _Inout_opt_
#define _Out_
#define _Out_opt_
#define _In_reads_(x)
#define _Out_writes_(x)
#define _Out_writes_bytes_(x)
#define _Requires_lock_held_(x)
#define APIENTRY
#define NTAPI
#define WINAPI
#define CALLBACK
#define CONST const
#define FAR
#define TRUE 1
#define FALSE 0
#define __GNU_EXTENSION __extension__
#define ASSERT(x) do { if (!(x)) { printf("FAIL assertion %s %s:%d\n", #x, __FILE__, __LINE__); exit(1); } } while (0)
#define DBG_DEFAULT_CHANNEL(x)
#define ERR(...) (cErrors++)
#define WARN(...) ((void)0)
#define CONTAINING_RECORD(p, t, f) ((t *)((char *)(p) - offsetof(t, f)))
#define RTL_NUMBER_OF(a) (sizeof(a) / sizeof((a)[0]))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define MAXUSHORT 0xffff
#define MAXULONG 0xffffffffu
#define MAXLONG 0x7fffffff
#define MAXULONGLONG UINT64_MAX
#define MAXULONG_PTR UINTPTR_MAX
#define PagedPool 0
#define GDITAG_VIDMEM 1
#define GDITAG_DDRAW 2
#define DDI_ERROR 0xffffffffu
#define HOOK_BITBLT 1
#define HOOK_STRETCHBLT 2
#define HOOK_TEXTOUT 8
#define HOOK_STROKEPATH 0x20
#define HOOK_FILLPATH 0x40
#define HOOK_LINETO 0x100
#define HOOK_COPYBITS 0x400
#define HOOK_SYNCHRONIZE 0x1000
#define HOOK_TRANSPARENTBLT 0x8000
#define HOOK_ALPHABLEND 0x10000
#define HOOK_GRADIENTFILL 0x20000
#define PDEV_DISABLED 0x40
#define PDEV_SOFTWARE_POINTER 0x80
#define STATUS_SUCCESS 0
#define STATUS_INVALID_HANDLE ((NTSTATUS)0xC0000008)
#define S_OK ((HRESULT)0)
#define S_FALSE ((HRESULT)1)
#define E_NOTIMPL ((HRESULT)0x80004001)
#define E_FAIL ((HRESULT)0x80004005)
#define E_OUTOFMEMORY ((HRESULT)0x8007000E)
#define E_INVALIDARG ((HRESULT)0x80070057)
#define NT_SUCCESS(s) ((s) >= 0)
#define MEM_COMMIT 1
#define MEM_RESERVE 2
#define MEM_RELEASE 4
#define PAGE_READWRITE 4
#define RtlZeroMemory(p, n) memset(p, 0, n)
#define RtlCopyMemory(d, s, n) memcpy(d, s, n)
#define FIELD_OFFSET(t, f) offsetof(t, f)
#define _HRESULT_DEFINED
#define _NO_COM
typedef void VOID, *PVOID, *LPVOID, *HANDLE, *DHPDEV, *HBITMAP, *HDC, *HWND;
typedef const void *LPCVOID;
typedef int BOOL, *LPBOOL;
typedef char CHAR, *LPSTR;
typedef uint16_t WCHAR, *LPWSTR, WORD, USHORT;
typedef unsigned char BOOLEAN, BYTE, UCHAR, *LPBYTE;
typedef int32_t LONG, *PLONG, *LPLONG, HRESULT, NTSTATUS, INT;
typedef uint32_t ULONG, *PULONG, FLONG, DWORD, *PDWORD, *LPDWORD, UINT;
typedef uint64_t ULONGLONG;
typedef int64_t LONGLONG;
typedef uintptr_t ULONG_PTR, SIZE_T, DWORD_PTR;
typedef intptr_t LONG_PTR;
typedef union { struct { DWORD LowPart; LONG HighPart; }; LONGLONG QuadPart; } LARGE_INTEGER, ULARGE_INTEGER;
typedef struct { LONG left, top, right, bottom; } RECT, RECTL, *LPRECT;
typedef struct { LONG x, y; } POINT;
typedef struct { LONG cx, cy; } SIZE;
typedef struct { BYTE peRed, peGreen, peBlue, peFlags; } PALETTEENTRY, *LPPALETTEENTRY;
typedef struct { DWORD Data1; WORD Data2, Data3; BYTE Data4[8]; } GUID, *LPGUID;
typedef struct _RGNDATA RGNDATA, *LPRGNDATA;
typedef struct _D3DNTHAL_CALLBACKS *LPD3DNTHAL_CALLBACKS;
typedef struct _D3DNTHAL_GLOBALDRIVERDATA *LPD3DNTHAL_GLOBALDRIVERDATA;
#define DEFINE_GUID(n, a, b, c, d0, d1, d2, d3, d4, d5, d6, d7) \
    static const GUID n __attribute__((unused)) = { a, b, c, { d0, d1, d2, d3, d4, d5, d6, d7 } }
#define IsEqualGUID(a, b) (!memcmp(a, b, sizeof(GUID)))
#include "ddraw.h"
#include "dvp.h"
#include "ddrawint.h"
#define __NTDDKCOMP__
#include "dmemmgr.h"

extern int cErrors, cAllocations, cAllocationsLeft, cUserBlocks;
static inline PVOID ExAllocatePoolZero(int Pool, SIZE_T cj, ULONG Tag)
{
    if (cAllocationsLeft == 0) return NULL;
    if (cAllocationsLeft > 0) cAllocationsLeft--;
    cAllocations++;
    ULONG *p = calloc(1, cj + 16);
    *p = Tag;
    return p + 4;
}
static inline VOID ExFreePoolWithTag(PVOID pv, ULONG Tag) { ULONG *p = (ULONG *)pv - 4; ASSERT(*p == Tag); cAllocations--; free(p); }

typedef struct _LIST_ENTRY { struct _LIST_ENTRY *Flink, *Blink; } LIST_ENTRY, *PLIST_ENTRY;
static inline VOID InitializeListHead(PLIST_ENTRY p) { p->Flink = p->Blink = p; }
static inline BOOLEAN IsListEmpty(const LIST_ENTRY *p) { return p->Flink == p; }
static inline VOID RemoveEntryList(PLIST_ENTRY p) { p->Flink->Blink = p->Blink; p->Blink->Flink = p->Flink; p->Flink = p->Blink = NULL; }
static inline VOID InsertTailList(PLIST_ENTRY h, PLIST_ENTRY p) { p->Flink = h; p->Blink = h->Blink; h->Blink->Flink = p; h->Blink = p; }

typedef struct { int Pcb, cMemory; } EPROCESS, *PEPROCESS;
typedef struct { PEPROCESS pOld; } KAPC_STATE;
extern PEPROCESS pCurrentProcess;
#define PsGetCurrentProcess() pCurrentProcess
#define NtCurrentProcess() ((HANDLE)(LONG_PTR)-1)
static inline VOID KeStackAttachProcess(int *pPcb, KAPC_STATE *pState) { pState->pOld = pCurrentProcess; pCurrentProcess = CONTAINING_RECORD(pPcb, EPROCESS, Pcb); }
static inline VOID KeUnstackDetachProcess(KAPC_STATE *pState) { pCurrentProcess = pState->pOld; }

typedef int EX_PUSH_LOCK;
extern int cCritical;
static inline VOID KeEnterCriticalRegion(void) { cCritical++; }
static inline VOID KeLeaveCriticalRegion(void) { ASSERT(cCritical > 0); cCritical--; }
static inline VOID ExAcquirePushLockExclusive(EX_PUSH_LOCK *p) { ASSERT(cCritical > 0); ASSERT(*p == 0); *p = 1; }
static inline VOID ExReleasePushLockExclusive(EX_PUSH_LOCK *p) { ASSERT(*p == 1); *p = 0; }

typedef struct { int cOwned; } *HSEMAPHORE;
static inline HSEMAPHORE EngCreateSemaphore(void) { return calloc(1, sizeof(int)); }
static inline VOID EngDeleteSemaphore(HSEMAPHORE h) { ASSERT(h->cOwned == 0); free(h); }
static inline VOID EngAcquireSemaphore(HSEMAPHORE h) { h->cOwned++; }
static inline VOID EngReleaseSemaphore(HSEMAPHORE h) { ASSERT(h->cOwned > 0); h->cOwned--; }
static inline BOOL EngIsSemaphoreOwnedByCurrentThread(HSEMAPHORE h) { return h->cOwned != 0; }

typedef enum { LDEV_DEVICE_DISPLAY, LDEV_DEVICE_META } LDEVTYPE;
typedef struct { LDEVTYPE ldevtype; } LDEVOBJ;
typedef struct _PDEVOBJ
{
    LDEVOBJ *pldev;
    DHPDEV dhpdev;
    DWORD dwAccelerationLevel;
    FLONG flFlags;
    LONG cPdevRefs;
    HSEMAPHORE hsemDevLock;
    LONG SafetyRemoveCount, SafetyRemoveLevel;
    struct { RECTL Exclude; } Pointer;
    struct
    {
        BOOL (*GetDirectDrawInfo)(DHPDEV, DD_HALINFO *, DWORD *, VIDEOMEMORY *, DWORD *, DWORD *);
        BOOL (*EnableDirectDraw)(DHPDEV, DD_CALLBACKS *, DD_SURFACECALLBACKS *, DD_PALETTECALLBACKS *);
        VOID (*DisableDirectDraw)(DHPDEV);
    } pfn;
    struct _ENGDIRECTDRAW *pDirectDraw;
    LIST_ENTRY DeviceBitmapList;
} PDEVOBJ, *PPDEVOBJ;
static inline VOID PDEVOBJ_vReference(PPDEVOBJ p) { ASSERT(p->cPdevRefs > 0); p->cPdevRefs++; }
static inline VOID PDEVOBJ_vRelease(PPDEVOBJ p) { ASSERT(!EngIsSemaphoreOwnedByCurrentThread(p->hsemDevLock)); ASSERT(p->cPdevRefs > 1); p->cPdevRefs--; }

enum { DCTYPE_DIRECT, DCTYPE_MEMORY };
typedef struct { int dctype; PPDEVOBJ ppdev; } DC, *PDC;
static inline PDC DC_LockDc(HDC h) { return (PDC)h; }
static inline VOID DC_UnlockDc(PDC p) { }
static inline BOOL NtGdiSetDeviceGammaRamp(HDC h, LPVOID p) { return FALSE; }

extern jmp_buf SehJump;
#define EXCEPTION_EXECUTE_HANDLER 1
#define _SEH2_TRY if (!setjmp(SehJump))
#define _SEH2_EXCEPT(x) else
#define _SEH2_END
#define KERNEL_ADDRESS(p) ((ULONG_PTR)(p) < 0x10000)
static inline VOID ProbeForRead(LPCVOID p, SIZE_T cj, ULONG a) { if (KERNEL_ADDRESS(p)) longjmp(SehJump, 1); }
static inline VOID ProbeForWrite(PVOID p, SIZE_T cj, ULONG a) { if (KERNEL_ADDRESS(p)) longjmp(SehJump, 1); }

extern int bUserMemoryFails;
static inline NTSTATUS ZwAllocateVirtualMemory(HANDLE h, PVOID *ppv, ULONG_PTR z, SIZE_T *pcj, ULONG t, ULONG p)
{
    if (bUserMemoryFails) return -1;
    *ppv = calloc(1, *pcj);
    cUserBlocks++; pCurrentProcess->cMemory++;
    return 0;
}
static inline NTSTATUS ZwFreeVirtualMemory(HANDLE h, PVOID *ppv, SIZE_T *pcj, ULONG t)
{
    ASSERT(pCurrentProcess->cMemory > 0);
    free(*ppv); cUserBlocks--; pCurrentProcess->cMemory--;
    return 0;
}
NTSTATUS ZwUnmapViewOfSection(HANDLE h, PVOID pv);
enum { KernelMode };
NTSTATUS KeDelayExecutionThread(int Mode, BOOLEAN bAlertable, LARGE_INTEGER *pli);
BOOL MouseSafetyOnDrawStart(PPDEVOBJ ppdev, LONG l, LONG t, LONG r, LONG b);
BOOL MouseSafetyOnDrawEnd(PPDEVOBJ ppdev, BOOL bWrote);
ULONG DEVBMP_cConvertAllToDib(PPDEVOBJ ppdev);
static inline HANDLE UlongToHandle(ULONG ul) { return (HANDLE)(ULONG_PTR)ul; }
static inline ULONG HandleToUlong(HANDLE h) { return (ULONG)(ULONG_PTR)h; }
'''

TEST = r'''
#include "@DDRAW@"

int cErrors, cAllocations, cAllocationsLeft = -1, cUserBlocks, cCritical, bUserMemoryFails;
static EPROCESS ProcessA, ProcessB;
PEPROCESS pCurrentProcess = &ProcessA;
jmp_buf SehJump;
static int cCases, cFailures;
static void Expect(const char *Name, int bOk) { cCases++; if (!bOk) { cFailures++; printf("FAIL %s\n", Name); } }

#define PITCH 4096
#define VISIBLE (600 * PITCH)
#define HEAP_LINES 168
static struct
{
    int cEnable, cDisable, cCreate, cDestroy, cBlt, cFlip, cLock, cUnlock, cMap, cUnmap, cExclusive, cFree, cToGdi;
    int Placement, cStillDrawing, cFreeable, bLockHandled, bRefuseEnable, bMapFails;
    DWORD dwBltFlags;
    DDCOLORKEY ckSrc;
    PDD_SURFACE_LOCAL pFlipTarget;
    FLATPTR fpHeld;
} Drv;
static int cUnmappedViews, cDelays, cPointerOn, cPointerOff, cEvicted, bEvictable;
static PDEVOBJ Pdev;
static LDEVOBJ Display = { LDEV_DEVICE_DISPLAY }, Meta = { LDEV_DEVICE_META };
static DC Screen;
#define DRIVER_CALL() ASSERT(EngIsSemaphoreOwnedByCurrentThread(Pdev.hsemDevLock))
#define DRIVER_DD(p) do { DRIVER_CALL(); ASSERT((p)->lpDD->dhpdev == Pdev.dhpdev); } while (0)

NTSTATUS ZwUnmapViewOfSection(HANDLE h, PVOID pv) { ASSERT(pv != NULL); ASSERT(pCurrentProcess == &ProcessA); cUnmappedViews++; return 0; }
NTSTATUS KeDelayExecutionThread(int Mode, BOOLEAN b, LARGE_INTEGER *pli) { cDelays++; return 0; }
BOOL MouseSafetyOnDrawStart(PPDEVOBJ p, LONG l, LONG t, LONG r, LONG b) { cPointerOff++; p->SafetyRemoveCount++; return TRUE; }
BOOL MouseSafetyOnDrawEnd(PPDEVOBJ p, BOOL bWrote) { cPointerOn++; p->SafetyRemoveCount--; return TRUE; }
static LIST_ENTRY Dfb;
ULONG DEVBMP_cConvertAllToDib(PPDEVOBJ p)
{
    DRIVER_CALL();
    if (!bEvictable) return 1;
    cEvicted++;
    VidMemFree(p->pDirectDraw->pvmList[0].lpHeap, Drv.fpHeld);
    Drv.fpHeld = 0;
    RemoveEntryList(&Dfb);
    return 0;
}

static DWORD DrvMapMemory(PDD_MAPMEMORYDATA p)
{
    DRIVER_DD(p);
    if (p->bMap) { if (Drv.bMapFails) { p->fpProcess = 0; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED; } Drv.cMap++; p->fpProcess = 0x40000000; }
    else { ASSERT(p->fpProcess == 0x40000000); Drv.cUnmap++; }
    p->ddRVal = DD_OK;
    return DDHAL_DRIVER_HANDLED;
}
static DWORD DrvCanCreate(PDD_CANCREATESURFACEDATA p)
{
    DRIVER_DD(p);
    p->ddRVal = p->bIsDifferentPixelFormat ? DDERR_INVALIDPIXELFORMAT : DD_OK;
    return DDHAL_DRIVER_HANDLED;
}
enum { PlaceRuntime, PlaceDriver, PlaceUser, PlaceBlock, PlaceFail };
static DWORD DrvCreate(PDD_CREATESURFACEDATA p)
{
    PDD_SURFACE_GLOBAL g = p->lplpSList[0]->lpGbl;
    DRIVER_DD(p);
    ASSERT(p->dwSCnt == 1);
    Drv.cCreate++;
    switch (Drv.Placement)
    {
        case PlaceDriver: g->fpVidMem = 0x700000; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED;
        case PlaceFail: p->ddRVal = DDERR_OUTOFVIDEOMEMORY; return DDHAL_DRIVER_HANDLED;
        case PlaceUser: g->fpVidMem = DDHAL_PLEASEALLOC_USERMEM; g->dwUserMemSize = 5000; break;
        case PlaceBlock: g->fpVidMem = DDHAL_PLEASEALLOC_BLOCKSIZE; g->dwBlockSizeX = 512; g->dwBlockSizeY = 4; g->lPitch = 777; break;
    }
    p->ddRVal = DD_OK;
    return DDHAL_DRIVER_NOTHANDLED;
}
static DWORD DrvWaitVb(PDD_WAITFORVERTICALBLANKDATA p) { DRIVER_DD(p); p->bIsInVB = TRUE; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED; }
static DWORD DrvDestroy(PDD_DESTROYSURFACEDATA p) { DRIVER_DD(p); Drv.cDestroy++; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED; }
static DWORD DrvFlip(PDD_FLIPDATA p)
{
    DRIVER_DD(p);
    if (Drv.cStillDrawing) { Drv.cStillDrawing--; p->ddRVal = DDERR_WASSTILLDRAWING; return DDHAL_DRIVER_HANDLED; }
    Drv.cFlip++; Drv.pFlipTarget = p->lpSurfTarg; p->ddRVal = DD_OK;
    return DDHAL_DRIVER_HANDLED;
}
static DWORD DrvBlt(PDD_BLTDATA p)
{
    DRIVER_DD(p);
    ASSERT(!p->IsClipped);
    ASSERT(p->Blt == NULL);
    ASSERT(p->prDestRects == NULL);
    ASSERT(p->bltFX.lpDDSZBufferDest == NULL);
    Drv.cBlt++; Drv.dwBltFlags = p->dwFlags; Drv.ckSrc = p->bltFX.ddckSrcColorkey; p->ddRVal = DD_OK;
    return DDHAL_DRIVER_HANDLED;
}
static DWORD DrvLock(PDD_LOCKDATA p)
{
    DRIVER_DD(p);
    Drv.cLock++;
    if (!Drv.bLockHandled) return DDHAL_DRIVER_NOTHANDLED;
    p->lpSurfData = (PVOID)(p->fpProcess + 0x1234); p->ddRVal = DD_OK;
    return DDHAL_DRIVER_HANDLED;
}
static DWORD DrvUnlock(PDD_UNLOCKDATA p) { DRIVER_DD(p); Drv.cUnlock++; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED; }
static DWORD DrvFree(PDD_FREEDRIVERMEMORYDATA p)
{
    DRIVER_DD(p);
    if (!Drv.cFreeable) { p->ddRVal = DDERR_OUTOFMEMORY; return DDHAL_DRIVER_HANDLED; }
    Drv.cFree++;
    if (--Drv.cFreeable == 0) { VidMemFree(Pdev.pDirectDraw->pvmList[0].lpHeap, Drv.fpHeld); Drv.fpHeld = 0; }
    p->ddRVal = DD_OK;
    return DDHAL_DRIVER_HANDLED;
}
static DWORD DrvExclusive(PDD_SETEXCLUSIVEMODEDATA p) { DRIVER_DD(p); Drv.cExclusive += p->dwEnterExcl ? 1 : -1; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED; }
static DWORD DrvToGdi(PDD_FLIPTOGDISURFACEDATA p) { DRIVER_DD(p); Drv.cToGdi++; p->ddRVal = DD_OK; return DDHAL_DRIVER_HANDLED; }
static DWORD DrvInfo(PDD_GETDRIVERINFODATA p)
{
    DRIVER_CALL();
    ASSERT(p->dhpdev == Pdev.dhpdev);
    p->ddRVal = DDERR_CURRENTLYNOTAVAIL;
    if (IsEqualGUID(&p->guidInfo, &GUID_NTCallbacks))
    {
        DD_NTCALLBACKS nt = { sizeof(nt) };
        nt.dwFlags = DDHAL_NTCB32_FREEDRIVERMEMORY | DDHAL_NTCB32_SETEXCLUSIVEMODE | DDHAL_NTCB32_FLIPTOGDISURFACE;
        nt.FreeDriverMemory = DrvFree; nt.SetExclusiveMode = DrvExclusive; nt.FlipToGDISurface = DrvToGdi;
        memcpy(p->lpvData, &nt, min(sizeof(nt), p->dwExpectedSize));
        p->dwActualSize = sizeof(nt); p->ddRVal = DD_OK;
    }
    return DDHAL_DRIVER_HANDLED;
}
static BOOL DrvEnable(DHPDEV d, DD_CALLBACKS *pc, DD_SURFACECALLBACKS *ps, DD_PALETTECALLBACKS *pp)
{
    DRIVER_CALL();
    if (Drv.bRefuseEnable) return FALSE;
    Drv.cEnable++;
    pc->dwFlags = DDHAL_CB32_MAPMEMORY | DDHAL_CB32_CANCREATESURFACE | DDHAL_CB32_CREATESURFACE | DDHAL_CB32_WAITFORVERTICALBLANK;
    pc->MapMemory = DrvMapMemory; pc->CanCreateSurface = DrvCanCreate; pc->CreateSurface = DrvCreate; pc->WaitForVerticalBlank = DrvWaitVb;
    ps->dwFlags = DDHAL_SURFCB32_DESTROYSURFACE | DDHAL_SURFCB32_FLIP | DDHAL_SURFCB32_BLT | DDHAL_SURFCB32_LOCK | DDHAL_SURFCB32_UNLOCK;
    ps->DestroySurface = DrvDestroy; ps->Flip = DrvFlip; ps->Blt = DrvBlt; ps->Lock = DrvLock; ps->Unlock = DrvUnlock;
    return TRUE;
}
static VOID DrvDisable(DHPDEV d) { DRIVER_CALL(); Drv.cDisable++; }
static BOOL DrvInfoQuery(DHPDEV d, DD_HALINFO *ph, DWORD *pcHeaps, VIDEOMEMORY *pvm, DWORD *pc4, DWORD *p4)
{
    ph->dwSize = sizeof(*ph);
    ph->dwFlags = DDHALINFO_GETDRIVERINFOSET;
    ph->GetDriverInfo = (PVOID)DrvInfo;
    ph->ddCaps.dwCaps = DDCAPS_BLT | DDCAPS_3D;
    ph->lpD3DGlobalDriverData = (PVOID)0xdeadbeef;
    ph->vmiData.dwDisplayWidth = 800; ph->vmiData.dwDisplayHeight = 600; ph->vmiData.lDisplayPitch = PITCH;
    ph->vmiData.pvPrimary = (PVOID)0xdeadbeef;
    ph->vmiData.dwOffscreenAlign = 16;
    ph->vmiData.ddpfDisplay.dwSize = sizeof(DDPIXELFORMAT); ph->vmiData.ddpfDisplay.dwFlags = DDPF_RGB;
    ph->vmiData.ddpfDisplay.dwRGBBitCount = 32; ph->vmiData.ddpfDisplay.dwRBitMask = 0xff0000;
    ph->vmiData.ddpfDisplay.dwGBitMask = 0xff00; ph->vmiData.ddpfDisplay.dwBBitMask = 0xff;
    *pcHeaps = 1; *pc4 = 1;
    if (pvm) { pvm[0].dwFlags = VIDMEM_ISRECTANGULAR; pvm[0].fpStart = VISIBLE; pvm[0].fpEnd = 0; pvm[0].dwWidth = PITCH; pvm[0].lpHeap = NULL; pvm[0].dwHeight = HEAP_LINES; }
    if (p4) *p4 = 0x32595559;
    return TRUE;
}

static void Start(void)
{
    memset(&Pdev, 0, sizeof(Pdev)); memset(&Drv, 0, sizeof(Drv));
    cUnmappedViews = cDelays = cPointerOn = cPointerOff = cEvicted = bEvictable = cErrors = 0;
    Pdev.pldev = &Display; Pdev.dhpdev = (DHPDEV)0x1234; Pdev.cPdevRefs = 1; Pdev.hsemDevLock = EngCreateSemaphore();
    Pdev.pfn.GetDirectDrawInfo = DrvInfoQuery; Pdev.pfn.EnableDirectDraw = DrvEnable; Pdev.pfn.DisableDirectDraw = DrvDisable;
    Pdev.Pointer.Exclude.right = -1;
    InitializeListHead(&Pdev.DeviceBitmapList);
    Screen.dctype = DCTYPE_DIRECT; Screen.ppdev = &Pdev;
    DDRAW_vAttachDevice(&Pdev);
}
static void Finish(const char *Name)
{
    int bIdle = Pdev.cPdevRefs == 1 && Drv.cEnable == Drv.cDisable && Drv.cExclusive == 0 && IsListEmpty(&gDdLocals);
    DDRAW_vDetachDevice(&Pdev);
    if (gpDdHandles) ExFreePoolWithTag(gpDdHandles, GDITAG_DDRAW);
    gpDdHandles = NULL; gcDdHandles = 0;
    if (cAllocations || cUserBlocks || cErrors || cCritical || !bIdle)
        printf("%s: %d pool, %d user, %d errors, refs %d\n", Name, cAllocations, cUserBlocks, cErrors, Pdev.cPdevRefs);
    Expect(Name, bIdle && !cAllocations && !cUserBlocks && !cErrors && !cCritical && Pdev.SafetyRemoveCount == 0 &&
           !ProcessA.cMemory && !ProcessB.cMemory);
    EngDeleteSemaphore(Pdev.hsemDevLock);
}
static HRESULT hrCreate;
static DD_SURFACE_GLOBAL gblLast;
static HANDLE Create(HANDLE hdd, HANDLE hOld, DWORD dwCaps, DWORD cx, DWORD cy)
{
    DD_CREATESURFACEDATA Data = {0}; DDSURFACEDESC Desc = {0};
    DD_SURFACE_GLOBAL g = {0}; DD_SURFACE_LOCAL l = {0}; DD_SURFACE_MORE m = {0};
    HANDLE h = hOld, hNew = NULL;
    Data.dwSCnt = 1; Data.ddRVal = 0x55; g.wWidth = cx; g.wHeight = cy; l.ddsCaps.dwCaps = dwCaps;
    Desc.dwSize = sizeof(Desc);
    if (NtGdiDdCreateSurface(hdd, &h, &Desc, &g, &l, &m, &Data, &hNew) != DDHAL_DRIVER_HANDLED) { hrCreate = 0x77; return NULL; }
    hrCreate = Data.ddRVal; gblLast = g;
    return hrCreate == DD_OK ? hNew : NULL;
}
static HRESULT Blt(HANDLE hDst, HANDLE hSrc, DWORD dwFlags, LONG r)
{
    DD_BLTDATA d; memset(&d, 0, sizeof(d));
    d.dwFlags = dwFlags; d.rDest.right = d.rSrc.right = r; d.rDest.bottom = d.rSrc.bottom = 8;
    d.prDestRects = (PVOID)0xbad; d.IsClipped = TRUE; d.Blt = (PVOID)0xbad; d.bltFX.lpDDSZBufferDest = (PVOID)0xbad; d.ddRVal = 0x55;
    return NtGdiDdBlt(hDst, hSrc, &d) == DDHAL_DRIVER_HANDLED ? d.ddRVal : 0x77;
}
static HRESULT Flip(HANDLE a, HANDLE b) { DD_FLIPDATA d = {0}; return NtGdiDdFlip(a, b, NULL, NULL, &d) == DDHAL_DRIVER_HANDLED ? d.ddRVal : 0x77; }
static PVOID pvLocked;
static HRESULT Lock(HANDLE h, const RECTL *prcl)
{
    DD_LOCKDATA d = {0};
    if (prcl) { d.bHasRect = TRUE; d.rArea = *prcl; }
    if (NtGdiDdLock(h, &d, NULL) != DDHAL_DRIVER_HANDLED) return 0x77;
    pvLocked = d.lpSurfData;
    return d.ddRVal;
}
static HRESULT Unlock(HANDLE h) { DD_UNLOCKDATA d = {0}; return NtGdiDdUnlock(h, &d) == DDHAL_DRIVER_HANDLED ? d.ddRVal : 0x77; }
static void Lose(void) { EngAcquireSemaphore(Pdev.hsemDevLock); DDRAW_vLoseSurfaces(&Pdev); EngReleaseSemaphore(Pdev.hsemDevLock); }
#define OFFSCREEN (DDSCAPS_OFFSCREENPLAIN | DDSCAPS_VIDEOMEMORY)

static void TestWddm(void)
{
    Start();
    DDRAW_vDetachDevice(&Pdev);
    Pdev.pfn.GetDirectDrawInfo = NULL;
    DDRAW_vAttachDevice(&Pdev);
    Expect("a WDDM display has no DirectDraw HAL", Pdev.pDirectDraw == NULL);
    Expect("user mode is refused a HAL object on a WDDM display", NtGdiDdCreateDirectDrawObject((HDC)&Screen) == NULL);
    Lose();
    Expect("a mode change of a WDDM display never reaches DirectDraw callbacks", !Drv.cEnable && !Drv.cDisable);
    Finish("a WDDM display leaves nothing behind");
}

static void TestObjects(void)
{
    HANDLE h, h2, hs, hStale;
    DC dcMeta = Screen;
    PDEVOBJ PdevMeta;
    int n;

    Start();
    Expect("DirectDraw stays off until it is used", !Drv.cEnable);
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    h2 = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    Expect("the first user enables DirectDraw once", h && h2 && h != h2 && Drv.cEnable == 1);
    hs = Create(h, NULL, OFFSCREEN, 64, 64);
    Expect("a surface handle is not a DirectDraw handle", hs && !NtGdiDdDeleteDirectDrawObject(hs) && !NtGdiDdDeleteSurfaceObject(h));
    pCurrentProcess = &ProcessB;
    Expect("another process cannot use the handles", !NtGdiDdDeleteDirectDrawObject(h) && !NtGdiDdDeleteSurfaceObject(hs) &&
           Lock(hs, NULL) == 0x77 && Blt(hs, NULL, DDBLT_COLORFILL, 8) == 0x77 && !Create(h, NULL, OFFSCREEN, 8, 8));
    pCurrentProcess = &ProcessA;
    Expect("surfaces of two objects do not mix", Blt(hs, Create(h2, NULL, OFFSCREEN, 64, 64), DDBLT_ROP, 8) == 0x77);
    hStale = hs;
    Expect("a surface is deleted once", NtGdiDdDeleteSurfaceObject(hs) && !NtGdiDdDeleteSurfaceObject(hs));
    hs = Create(h, NULL, OFFSCREEN, 64, 64);
    Expect("a reused slot refuses the old handle", hs != hStale && !NtGdiDdDeleteSurfaceObject(hStale));
    for (n = 0; n < 5; n++)
    {
        static const ULONG_PTR Bad[] = { 0, 1, 0xffff, 0x10000, 0xffffffff };
        Expect("an invented handle is refused", !NtGdiDdDeleteDirectDrawObject((HANDLE)Bad[n]));
    }
    Expect("one user of two keeps DirectDraw enabled", NtGdiDdDeleteDirectDrawObject(h) && !Drv.cDisable);
    Expect("the last user disables DirectDraw", NtGdiDdDeleteDirectDrawObject(h2) && Drv.cDisable == 1);
    Expect("a deleted object takes its surfaces along", !NtGdiDdDeleteSurfaceObject(hs));

    PdevMeta = Pdev; PdevMeta.pldev = &Meta; dcMeta.ppdev = &PdevMeta; dcMeta.dctype = DCTYPE_DIRECT;
    Expect("the desktop of several displays has no object", !NtGdiDdCreateDirectDrawObject((HDC)&dcMeta));
    Pdev.flFlags |= PDEV_DISABLED;
    Expect("a disabled display has no object", !NtGdiDdCreateDirectDrawObject((HDC)&Screen));
    Pdev.flFlags &= ~PDEV_DISABLED;
    Drv.bRefuseEnable = 1;
    Expect("a driver may refuse DirectDraw", !NtGdiDdCreateDirectDrawObject((HDC)&Screen));
    Drv.bRefuseEnable = 0;
    Finish("objects leave nothing behind");

    for (n = 0; n < 2; n++)
    {
        Start();
        cAllocationsLeft = n;
        h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
        cAllocationsLeft = -1;
        Expect("low memory creates no object", h == NULL);
        Finish("a failed creation leaves nothing behind");
    }
}

static void TestQuery(void)
{
    HANDLE h;
    DD_HALINFO Hal;
    DWORD Flags[3], cHeaps = 0, c4 = 0, Four = 0;
    VIDEOMEMORY vm;
    DD_GETDRIVERINFODATA Info = {0};
    DD_NTCALLBACKS Nt;

    Start();
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    Expect("the HAL describes itself", NtGdiDdQueryDirectDrawObject(h, &Hal, Flags, NULL, NULL, NULL, NULL, &cHeaps, &vm, &c4, &Four) &&
           cHeaps == 1 && c4 == 1 && Four == 0x32595559 && Hal.vmiData.dwDisplayWidth == 800);
    Expect("no kernel address is returned", !Hal.vmiData.pvPrimary && !Hal.GetDriverInfo && !Hal.lpD3DGlobalDriverData && !vm.lpHeap);
    Expect("Direct3D is not offered on the HAL", !(Hal.ddCaps.dwCaps & DDCAPS_3D) && (Hal.ddCaps.dwCaps & DDCAPS_BLT));
    Expect("a bad output pointer fails the query", !NtGdiDdQueryDirectDrawObject(h, NULL, Flags, NULL, NULL, NULL, NULL, &cHeaps, NULL, &c4, NULL));
    Info.guidInfo = GUID_NTCallbacks; Info.lpvData = &Nt; Info.dwExpectedSize = sizeof(Nt);
    memset(&Nt, 0xcc, sizeof(Nt));
    Expect("callback queries return flags only", NtGdiDdGetDriverInfo(h, &Info) == DDHAL_DRIVER_HANDLED && Info.ddRVal == DD_OK &&
           Nt.dwFlags && !Nt.FreeDriverMemory && !Nt.SetExclusiveMode && !Nt.FlipToGDISurface);
    NtGdiDdDeleteDirectDrawObject(h);
    Finish("queries leave nothing behind");
}

static void TestPlacement(void)
{
    HANDLE h, hs, ah[4];
    int n;
    DD_CREATESURFACEDATA Data = {0}; DDSURFACEDESC Desc = {0};
    DD_SURFACE_GLOBAL g[2] = {{0}}; DD_SURFACE_LOCAL l[2] = {{0}}; DD_SURFACE_MORE m[2] = {{0}};
    HANDLE ahIn[2] = {0}, ahOut[2] = {0};

    Start();
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    hs = Create(h, NULL, DDSCAPS_PRIMARYSURFACE, 1, 1);
    Expect("the primary is the visible screen", hs && gblLast.wWidth == 800 && gblLast.wHeight == 600 && gblLast.lPitch == PITCH && !Drv.cCreate);
    NtGdiDdDeleteSurfaceObject(hs);
    Expect("the driver does not hear about the primary", !Drv.cDestroy);

    hs = Create(h, NULL, OFFSCREEN, 100, 10);
    Expect("the runtime places a surface in a heap", hs && gblLast.fpVidMem >= VISIBLE && gblLast.fpVidMem + 10 * PITCH <= VISIBLE + HEAP_LINES * PITCH && gblLast.lPitch == PITCH);
    Expect("the heap address is not returned", gblLast.lpVidMemHeap == NULL);
    NtGdiDdDeleteSurfaceObject(hs);
    Expect("a surface the driver ignored is not destroyed by it", Drv.cCreate == 1 && !Drv.cDestroy);

    Drv.Placement = PlaceDriver;
    hs = Create(h, NULL, OFFSCREEN, 100, 10);
    Expect("the driver may place a surface", hs && gblLast.fpVidMem == 0x700000);
    NtGdiDdDeleteSurfaceObject(hs);
    Expect("the driver destroys what it placed", Drv.cDestroy == 1);

    Drv.Placement = PlaceUser;
    hs = Create(h, NULL, OFFSCREEN, 100, 10);
    Expect("the driver may ask for user memory", hs && cUserBlocks == 1);
    Expect("user memory is locked at its own address", Lock(hs, NULL) == DD_OK && pvLocked == (PVOID)gblLast.fpVidMem && Unlock(hs) == DD_OK);
    NtGdiDdDeleteSurfaceObject(hs);
    Expect("user memory is freed and the driver told", !cUserBlocks && Drv.cDestroy == 2);
    bUserMemoryFails = 1;
    Expect("missing user memory fails the surface", !Create(h, NULL, OFFSCREEN, 100, 10) && hrCreate == DDERR_OUTOFMEMORY && Drv.cDestroy == 3);
    bUserMemoryFails = 0;

    Drv.Placement = PlaceBlock;
    hs = Create(h, NULL, OFFSCREEN, 100, 10);
    Expect("the driver may choose the block size and pitch", hs && gblLast.lPitch == 777);
    NtGdiDdDeleteSurfaceObject(hs);
    Drv.Placement = PlaceFail;
    Expect("a driver error fails the surface", !Create(h, NULL, OFFSCREEN, 100, 10) && hrCreate == DDERR_OUTOFVIDEOMEMORY);
    Drv.Placement = PlaceRuntime;

    Expect("system memory stays in user mode", !Create(h, NULL, DDSCAPS_SYSTEMMEMORY, 8, 8) && hrCreate == DDERR_UNSUPPORTED);
    Expect("render targets are refused", !Create(h, NULL, OFFSCREEN | DDSCAPS_3DDEVICE, 8, 8) && hrCreate == DDERR_UNSUPPORTED);
    Expect("an empty surface is refused", !Create(h, NULL, OFFSCREEN, 0, 8) && hrCreate == DDERR_INVALIDPARAMS);
    Expect("a huge surface is refused", !Create(h, NULL, OFFSCREEN, 0xffffffff, 0xffffffff) && hrCreate == DDERR_INVALIDPARAMS);

    Data.dwSCnt = 2; Desc.dwSize = sizeof(Desc);
    l[0].ddsCaps.dwCaps = l[1].ddsCaps.dwCaps = OFFSCREEN;
    g[0].wWidth = 64; g[0].wHeight = 64; g[1].wWidth = 64; g[1].wHeight = HEAP_LINES + 1;
    Expect("a chain that does not fit fails", NtGdiDdCreateSurface(h, ahIn, &Desc, g, l, m, &Data, ahOut) == DDHAL_DRIVER_HANDLED &&
           Data.ddRVal == DDERR_OUTOFVIDEOMEMORY && !ahOut[0] && !ahOut[1]);
    hs = Create(h, NULL, OFFSCREEN, PITCH / 4, HEAP_LINES);
    Expect("a failed chain gives its memory back", hs != NULL);
    Expect("a full heap is reported", !Create(h, NULL, OFFSCREEN, 8, 8) && hrCreate == DDERR_OUTOFVIDEOMEMORY);
    NtGdiDdDeleteSurfaceObject(hs);

    Data.dwSCnt = 0;
    Expect("an empty chain is refused", NtGdiDdCreateSurface(h, ahIn, &Desc, g, l, m, &Data, ahOut) == DDHAL_DRIVER_NOTHANDLED);
    Data.dwSCnt = 0xffffffff;
    Expect("an endless chain is refused", NtGdiDdCreateSurface(h, ahIn, &Desc, g, l, m, &Data, ahOut) == DDHAL_DRIVER_NOTHANDLED);

    Drv.fpHeld = VIDMEM_fpAllocate(Pdev.pDirectDraw->pvmList[0].lpHeap, PITCH, HEAP_LINES, NULL, NULL, NULL);
    Drv.cFreeable = 3;
    hs = Create(h, NULL, OFFSCREEN, 64, 64);
    Expect("the driver frees its memory until the surface fits", hs && Drv.cFree == 3);
    NtGdiDdDeleteSurfaceObject(hs);
    Drv.fpHeld = VIDMEM_fpAllocate(Pdev.pDirectDraw->pvmList[0].lpHeap, PITCH, HEAP_LINES, NULL, NULL, NULL);
    InsertTailList(&Pdev.DeviceBitmapList, &Dfb); bEvictable = 1;
    hs = Create(h, NULL, OFFSCREEN, 64, 64);
    Expect("device bitmaps make room for DirectDraw", hs && cEvicted == 1);
    NtGdiDdDeleteSurfaceObject(hs);

    for (n = 0; n < 8; n++)
    {
        cAllocationsLeft = n;
        hs = Create(h, NULL, OFFSCREEN, 64, 64);
        cAllocationsLeft = -1;
        if (hs) NtGdiDdDeleteSurfaceObject(hs);
    }
    for (n = 0; n < 4; n++) ah[n] = Create(h, NULL, OFFSCREEN, 64, 16);
    Expect("surfaces do not share memory", ah[0] && ah[1] && ah[2] && ah[3]);
    Expect("surfaces attach once", NtGdiDdAttachSurface(ah[0], ah[1]) && NtGdiDdAttachSurface(ah[0], ah[1]) && NtGdiDdAttachSurface(ah[2], ah[0]) &&
           !NtGdiDdAttachSurface(ah[0], ah[0]));
    Expect("surfaces detach", NtGdiDdUnattachSurface(ah[0], ah[1]) == STATUS_SUCCESS && NtGdiDdUnattachSurface(ah[0], NULL) == STATUS_INVALID_HANDLE);
    NtGdiDdDeleteDirectDrawObject(h);
    Finish("placement leaves nothing behind");
}

static void TestDrawing(void)
{
    HANDLE h, hp, ha, hb;
    DD_SETCOLORKEYDATA Key = {0};
    DD_WAITFORVERTICALBLANKDATA Vb = {0};
    RECTL rcl = { 10, 2, 20, 4 }, rclBad = { 60, 0, 65, 4 };

    Start();
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    hp = Create(h, NULL, DDSCAPS_PRIMARYSURFACE, 0, 0);
    ha = Create(h, NULL, OFFSCREEN, 64, 16);
    hb = Create(h, NULL, OFFSCREEN, 64, 16);
    Expect("the driver fills", Blt(ha, NULL, DDBLT_COLORFILL, 64) == DD_OK && Drv.cBlt == 1);
    Expect("the driver copies", Blt(hb, ha, DDBLT_ROP, 64) == DD_OK && Drv.cBlt == 2);
    Expect("a rectangle outside the surface is refused", Blt(ha, NULL, DDBLT_COLORFILL, 65) == DDERR_INVALIDRECT &&
           Blt(hp, ha, DDBLT_ROP, 65) == DDERR_INVALIDRECT && Blt(ha, NULL, DDBLT_COLORFILL, 0) == DDERR_INVALIDRECT && Drv.cBlt == 2);
    Expect("a copy needs a source", Blt(ha, NULL, DDBLT_ROP, 8) == 0x77 && Drv.cBlt == 2);
    Expect("unknown flags are refused", Blt(ha, NULL, DDBLT_COLORFILL | DDBLT_ROTATIONANGLE, 8) == 0x77 && Drv.cBlt == 2);
    Key.dwFlags = DDCKEY_SRCBLT; Key.ckNew.dwColorSpaceLowValue = Key.ckNew.dwColorSpaceHighValue = 0xff00ff;
    NtGdiDdSetColorKey(ha, &Key);
    Expect("the surface color key reaches the driver as an override", Blt(hb, ha, DDBLT_ROP | DDBLT_KEYSRC, 8) == DD_OK &&
           (Drv.dwBltFlags & (DDBLT_KEYSRC | DDBLT_KEYSRCOVERRIDE)) == DDBLT_KEYSRCOVERRIDE && Drv.ckSrc.dwColorSpaceLowValue == 0xff00ff);

    Expect("a lock maps video memory once", Lock(ha, NULL) == DD_OK && Lock(hb, &rcl) == DD_OK && Drv.cMap == 1);
    Expect("a locked rectangle points at its first pixel", (FLATPTR)pvLocked == 0x40000000 + (FLATPTR)VISIBLE + gblLast.fpVidMem - VISIBLE + 2 * PITCH + 40);
    Expect("a lock outside the surface is refused", Lock(ha, &rclBad) == DDERR_INVALIDRECT);
    Expect("locks are counted", Unlock(ha) == DD_OK && Unlock(hb) == DD_OK && Unlock(hb) == DDERR_NOTLOCKED && Drv.cUnlock == 2);
    Drv.bLockHandled = 1;
    Expect("the driver may return its own pointer", Lock(ha, NULL) == DD_OK && pvLocked == (PVOID)0x40001234 && Unlock(ha) == DD_OK);
    Drv.bLockHandled = 0;

    Pdev.flFlags |= PDEV_SOFTWARE_POINTER; Pdev.Pointer.Exclude.right = 32;
    Blt(ha, NULL, DDBLT_COLORFILL, 8);
    Expect("off-screen drawing keeps the pointer", cPointerOff == 0);
    Blt(hp, NULL, DDBLT_COLORFILL, 8);
    Expect("drawing on the screen hides a software pointer", cPointerOff == 1 && cPointerOn == 1);
    Lock(hp, NULL);
    Expect("a locked screen hides the pointer until the unlock", cPointerOff == 2 && cPointerOn == 1 && Unlock(hp) == DD_OK && cPointerOn == 2);
    Vb.dwFlags = DDWAITVB_BLOCKBEGIN;
    Expect("the driver waits for the blank", NtGdiDdWaitForVerticalBlank(h, &Vb) == DDHAL_DRIVER_HANDLED && Vb.bIsInVB);
    Vb.dwFlags = 0x40;
    Expect("an unknown wait is refused", NtGdiDdWaitForVerticalBlank(h, &Vb) == DDHAL_DRIVER_NOTHANDLED);
    Lock(hp, NULL); Lock(ha, NULL);
    NtGdiDdDeleteDirectDrawObject(h);
    Expect("deletion unlocks and unmaps", Drv.cLock == Drv.cUnlock && Drv.cMap == Drv.cUnmap && cPointerOff == cPointerOn);
    Finish("drawing leaves nothing behind");
}

static HANDLE Chain(HANDLE *ph, HANDLE *phBack)
{
    HANDLE h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    *ph = Create(h, NULL, DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP, 0, 0);
    *phBack = Create(h, NULL, OFFSCREEN | DDSCAPS_BACKBUFFER, 800, 600);
    return h;
}

static void TestFlip(void)
{
    HANDLE h, hp, hb, hSmall;

    Start();
    Drv.Placement = PlaceDriver;
    h = Chain(&hp, &hb);
    hSmall = Create(h, NULL, OFFSCREEN, 64, 16);
    Expect("a flip needs equal surfaces", Flip(hp, hSmall) == DDERR_INVALIDPARAMS && Flip(hp, hp) == 0x77 && !Drv.cFlip);
    Expect("the driver flips", Flip(hp, hb) == DD_OK && Drv.cFlip == 1);
    Expect("the back buffer is on screen", Pdev.pDirectDraw->pVisible && Drv.pFlipTarget == &Pdev.pDirectDraw->pVisible->ddLocal);
    Expect("flipping back shows the desktop", Flip(hb, hp) == DD_OK && !Pdev.pDirectDraw->pVisible);
    Drv.cStillDrawing = 1;
    Expect("a busy flip changes nothing", Flip(hp, hb) == DDERR_WASSTILLDRAWING && !Pdev.pDirectDraw->pVisible);
    Flip(hp, hb);
    Drv.cStillDrawing = 2;
    Expect("deleting the visible surface returns to the desktop", NtGdiDdDeleteSurfaceObject(hb) && !Pdev.pDirectDraw->pVisible && cDelays == 2 && Drv.cToGdi == 1);
    hb = Create(h, NULL, OFFSCREEN | DDSCAPS_BACKBUFFER, 800, 600);
    Flip(hp, hb);
    Expect("deleting the primary returns to the desktop first", NtGdiDdDeleteSurfaceObject(hp) && !Pdev.pDirectDraw->pVisible);
    NtGdiDdDeleteDirectDrawObject(h);
    Finish("flips leave nothing behind");

    Start();
    Drv.Placement = PlaceDriver;
    Chain(&hp, &hb);
    Flip(hp, hb);
    DDRAW_vCleanupProcess();
    Expect("process exit returns to the desktop", Drv.cToGdi == 1 && Drv.cFlip == 2);
    Finish("process exit leaves nothing behind");
}

static void TestLoss(void)
{
    HANDLE h, hp, ha;
    BOOL bNew = 5;
    DD_SETEXCLUSIVEMODEDATA Excl = {0};

    Start();
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    hp = Create(h, NULL, DDSCAPS_PRIMARYSURFACE, 0, 0);
    ha = Create(h, NULL, OFFSCREEN, 64, 16);
    Excl.dwEnterExcl = TRUE; NtGdiDdSetExclusiveMode(h, &Excl);
    Expect("the driver hears about exclusive mode", Drv.cExclusive == 1);
    Lock(ha, NULL);
    pCurrentProcess = &ProcessB;
    Lose();
    pCurrentProcess = &ProcessA;
    Expect("a mode change disables DirectDraw", Drv.cDisable == 1 && Drv.cExclusive == 0 && Drv.cUnlock == 1);
    Expect("the view of video memory outlives the mode change", !cUnmappedViews && !Drv.cUnmap);
    Expect("lost surfaces say so", Blt(ha, NULL, DDBLT_COLORFILL, 8) == DDERR_SURFACELOST && Lock(hp, NULL) == DDERR_SURFACELOST &&
           Flip(hp, ha) == DDERR_SURFACELOST && !Create(h, NULL, OFFSCREEN, 8, 8) && hrCreate == DDERR_SURFACELOST && !Drv.cBlt);
    Pdev.flFlags |= PDEV_DISABLED;
    Expect("a disabled display does not recover", !NtGdiDdReenableDirectDrawObject(h, &bNew));
    Pdev.flFlags &= ~PDEV_DISABLED;
    Expect("the object recovers in the new mode", NtGdiDdReenableDirectDrawObject(h, &bNew) && bNew == TRUE && Drv.cEnable == 2);
    Expect("an outstanding lock keeps the old view", !cUnmappedViews);
    Expect("a surface stays lost until it is created again", Blt(ha, NULL, DDBLT_COLORFILL, 8) == DDERR_SURFACELOST);
    Expect("the old lock can still be released", Unlock(ha) == DDERR_SURFACELOST && Unlock(ha) == DDERR_NOTLOCKED);
    Expect("an active object has no new mode", NtGdiDdReenableDirectDrawObject(h, &bNew) && bNew == FALSE);
    Expect("a lost surface keeps its handle when it is restored", Create(h, ha, OFFSCREEN, 64, 16) == ha && Blt(ha, NULL, DDBLT_COLORFILL, 8) == DD_OK);
    Expect("a live surface is not placed twice", !Create(h, ha, OFFSCREEN, 64, 16) && hrCreate == DDERR_INVALIDPARAMS && Blt(ha, NULL, DDBLT_COLORFILL, 8) == DD_OK);
    Lock(ha, NULL); Unlock(ha);
    Lose(); Lose();
    Expect("the second loss is idempotent", Drv.cDisable == 2);
    NtGdiDdDeleteDirectDrawObject(h);
    Expect("deletion removes the old view", cUnmappedViews == 1);
    Finish("a lost object leaves nothing behind");

    Start();
    Drv.bMapFails = 1;
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    ha = Create(h, NULL, OFFSCREEN, 64, 16);
    Expect("an unmapped lock fails", Lock(ha, NULL) == DDERR_GENERIC && pvLocked == NULL && !Drv.cLock);
    cErrors = 0;
    DDRAW_vCleanupProcess();
    Finish("a failed mapping leaves nothing behind");
}

static void TestKernelLock(void)
{
    HANDLE h, hs;
    PDD_SURFACE_LOCAL pl;

    Start();
    h = NtGdiDdCreateDirectDrawObject((HDC)&Screen);
    hs = Create(h, NULL, OFFSCREEN, 64, 16);
    pl = EngLockDirectDrawSurface(hs);
    Expect("a driver locks a surface by handle", pl && pl->lpGbl->wWidth == 64);
    NtGdiDdDeleteDirectDrawObject(h);
    Expect("a deleted surface waits for the driver", pl->lpGbl->wWidth == 64 && !EngLockDirectDrawSurface(hs) && EngUnlockDirectDrawSurface(pl));
    Expect("a NULL surface is refused", !EngUnlockDirectDrawSurface(NULL));
    Finish("driver locks leave nothing behind");
}

int main(void)
{
    TestWddm();
    TestObjects();
    TestQuery();
    TestPlacement();
    TestDrawing();
    TestFlip();
    TestLoss();
    TestKernelLock();
    printf("%d cases, %d failures\n", cCases, cFailures);
    return cFailures != 0;
}
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--cc', required=True)
    args = parser.parse_args()
    gdi = args.root / 'subsystems/win/win32k/gdi'
    psdk = args.root / 'sdk/include/psdk'
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / 'win32k.h').write_text(HEADER)
        for name in ('ddraw.h', 'dvp.h', 'ddrawint.h', 'dmemmgr.h'):
            (tmp / name).write_bytes((psdk / name).read_bytes())
        (tmp / 'test.c').write_text(TEST.replace('@DDRAW@', str((gdi / 'ntgdi/ddraw.c').resolve())))
        subprocess.run([args.cc, '-std=gnu11', '-O1', '-g', '-Wall', '-Wno-unused-variable', '-Wno-unused-function',
                        '-Wno-missing-braces', '-Wno-unknown-pragmas',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', str(tmp), '-I', str(gdi / 'eng'),
                        str(tmp / 'test.c'), str(gdi / 'eng/ddobj.c'), str(gdi / 'eng/vidmem.c'), '-o', str(tmp / 'test')], check=True)
        subprocess.run([str(tmp / 'test')], check=True)


if __name__ == '__main__':
    main()
