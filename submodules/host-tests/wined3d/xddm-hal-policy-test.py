#!/usr/bin/env python3
# PROJECT:     LiberNT host-native tests
# LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
# PURPOSE:     Hardware Direct3D and the DirectDraw driver path on a display without a WDDM adapter
# COPYRIGHT:   Copyright 2026 LiberNT
import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--root', required=True, type=pathlib.Path)
parser.add_argument('--cc', required=True)
args = parser.parse_args()
wine = args.root / 'dll/directx/wine'


def function(path, name):
    source = (wine / path).read_text(errors='replace').replace('\r\n', '\n')
    return re.search(r'(?ms)^[A-Za-z_][^\n;]*\b' + name + r'\((?:[^;{]*)\n\{.*?^\}\n', source).group(0)


def between(path, start, end):
    source = (wine / path).read_text(errors='replace').replace('\r\n', '\n')
    first = source.index(start)
    return source[first:source.index(end, first)]


def runtime(version):
    directx = f'd3d{version}/directx.c'
    prefix = f'd3d{version}'
    names = [f'{prefix}_device_type_available']
    methods = ['CheckDeviceType', 'CheckDeviceFormat', 'CheckDeviceMultiSampleType', 'CheckDepthStencilMatch', 'GetDeviceCaps']
    if version == 9:
        methods.append('CheckDeviceFormatConversion')
    source = (wine / directx).read_text()
    body = ''
    if f'{names[0]}(' in source:
        body += function(directx, names[0])
    body += ''.join(function(directx, f'{prefix}_{method}') for method in methods)
    body += function(directx, f'{prefix}_init')
    header = (wine / f'{prefix}/{prefix}_private.h').read_text()
    structure = re.search(r'(?ms)^struct ' + prefix + r'\n\{.*?^\};', header).group(0)
    device = (wine / f'{prefix}/device.c').read_text()
    start = device.index('output_idx = adapter;', device.index('HRESULT device_init('))
    create = re.sub(r'device->(?:IDirect3DDevice|device_parent\.ops)[^;]*;', '', device[start:device.index('device->immediate_context =', start)])
    return structure, body, create


PRELUDE = r'''
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef int BOOL; typedef int HRESULT; typedef unsigned int DWORD, UINT, ULONG; typedef int LONG; typedef void IUnknown, *HWND;
typedef unsigned char BYTE;
typedef DWORD D3DDEVTYPE, D3DFORMAT, D3DRESOURCETYPE, D3DMULTISAMPLE_TYPE;
#define TRUE 1
#define FALSE 0
#define WINAPI
#define CDECL
#define __REACTOS__ 1
#define TRACE(...) ((void)0)
#define WARN TRACE
#define ERR TRACE
#define FIXME TRACE
#define FAILED(hr) ((hr) < 0)
#define SUCCEEDED(hr) ((hr) >= 0)
#define S_OK 0
#define D3D_OK 0
#define E_OUTOFMEMORY ((HRESULT)0x8007000e)
#define D3DERR_INVALIDCALL ((HRESULT)0x8876086c)
#define D3DERR_NOTAVAILABLE ((HRESULT)0x8876086a)
#define WINED3DERR_INVALIDCALL D3DERR_INVALIDCALL
#define WINED3DERR_NOTAVAILABLE D3DERR_NOTAVAILABLE
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define MAKEFOURCC(a, b, c, d) ((a) | (b) << 8 | (c) << 16 | (d) << 24)
#define D3DDEVTYPE_HAL 1
#define D3DDEVTYPE_REF 2
#define D3DDEVTYPE_SW 3
#define D3DDEVTYPE_NULLREF 4
enum { D3DRTYPE_SURFACE = 1, D3DRTYPE_VOLUME, D3DRTYPE_TEXTURE, D3DRTYPE_VOLUMETEXTURE, D3DRTYPE_CUBETEXTURE, D3DRTYPE_VERTEXBUFFER, D3DRTYPE_INDEXBUFFER };
#define D3DFMT_UNKNOWN 0
#define D3DFMT_X8R8G8B8 22
#define D3DFMT_R5G6B5 23
#define D3DFMT_X1R5G5B5 24
#define D3DFMT_RESZ 0x5a534552
#define D3DUSAGE_RENDERTARGET 1
#define D3DMULTISAMPLE_NONE 0
#define D3DMULTISAMPLE_16_SAMPLES 16
#define WINED3D_MULTISAMPLE_NON_MASKABLE 1
#define WINED3DUSAGE_MASK 0xffff
#define WINED3DUSAGE_QUERY_MASK 0xff0000
#define WINED3DUSAGE_LEGACY_CUBEMAP 0x1000000
#define WINED3D_BIND_SHADER_RESOURCE 8
#define WINED3DFMT_UNKNOWN 0
#define WINED3DFMT_D24_UNORM_S8_UINT 75
#define WINED3DADAPTER_DEFAULT 0
#define D3DCREATE_FPU_PRESERVE 0x2
#define D3DCREATE_PUREDEVICE 0x10
#define D3DCREATE_SOFTWARE_VERTEXPROCESSING 0x20
#define D3DCREATE_HARDWARE_VERTEXPROCESSING 0x40
#define D3DCREATE_MIXED_VERTEXPROCESSING 0x80
#define D3DCREATE_MULTITHREADED 0x4
#define D3DCREATE_DISABLE_DRIVER_MANAGEMENT 0x100
#define D3DCREATE_ADAPTERGROUP_DEVICE 0x200
#define D3DCREATE_DISABLE_DRIVER_MANAGEMENT_EX 0x400
#define D3DCREATE_NOWINDOWCHANGES 0x800
#define D3DCREATE_DISABLE_PSGP_THREADING 0x2000
#define D3DCREATE_ENABLE_PRESENTSTATS 0x4000
#define D3DCREATE_DISABLE_PRINTSCREEN 0x8000
#define D3DCREATE_SCREENSAVER 0x10000000
enum wined3d_device_type { WINED3D_DEVICE_TYPE_HAL = 1, WINED3D_DEVICE_TYPE_REF, WINED3D_DEVICE_TYPE_SW, WINED3D_DEVICE_TYPE_NULLREF };
enum wined3d_resource_type { WINED3D_RTYPE_TEXTURE_2D, WINED3D_RTYPE_TEXTURE_3D };
enum wined3d_multisample_type { WINED3D_MS };
#define WINEDDCAPS_3D 1
#define WINEDDSCAPS_BACKBUFFER 0x4
#define WINEDDSCAPS_COMPLEX 0x8
#define WINEDDSCAPS_FRONTBUFFER 0x20
#define WINEDDSCAPS_3DDEVICE 0x2000
#define WINEDDSCAPS_OWNDC 0x40000
enum { WINED3DDEVCAPS_EXECUTEVIDEOMEMORY = 1, WINED3DDEVCAPS_TLVERTEXVIDEOMEMORY = 2, WINED3DDEVCAPS_TEXTUREVIDEOMEMORY = 4,
       WINED3DDEVCAPS_HWTRANSFORMANDLIGHT = 8, WINED3DDEVCAPS_PUREDEVICE = 16, WINED3DDEVCAPS_HWRASTERIZATION = 32 };
enum { WINED3D_PRESENT_CONVERSION = 1, WINED3D_HANDLE_RESTORE = 2, WINED3D_PIXEL_CENTER_INTEGER = 4, WINED3D_SRGB_READ_WRITE_CONTROL = 8,
       WINED3D_LEGACY_UNBOUND_RESOURCE_COLOR = 16, WINED3D_NO_PRIMITIVE_RESTART = 32, WINED3D_LEGACY_CUBEMAP_FILTERING = 64,
       WINED3D_NORMALIZED_DEPTH_BIAS = 128, WINED3D_NO_DRAW_INDIRECT = 256, WINED3D_RESTORE_MODE_ON_ACTIVATE = 512, WINED3D_LEGACY_DEPTH_BIAS = 1024 };
struct wined3d_caps { enum wined3d_device_type DeviceType; DWORD DevCaps; struct { DWORD caps, dds_caps; } ddraw_caps; };
struct wined3d_adapter { unsigned int kmt_adapter; };
struct wined3d_output { struct wined3d_adapter *adapter; };
struct wined3d { int ref; };
typedef struct { void *lpVtbl; } IDirect3D9Ex, IDirect3D8;
typedef struct { DWORD DevCaps; } D3DCAPS9, D3DCAPS8;
static struct wined3d_adapter Adapter; static struct wined3d_output Output = { &Adapter }; static struct wined3d Wined3d;
static int created, locked, cases, failures;
static void wined3d_mutex_lock(void) { locked++; }
static void wined3d_mutex_unlock(void) { locked--; }
static struct wined3d *wined3d_create(DWORD flags) { return &Wined3d; }
static void wined3d_decref(struct wined3d *w) {}
static UINT wined3d_get_adapter_count(struct wined3d *w) { return 1; }
static struct wined3d_adapter *wined3d_get_adapter(struct wined3d *w, UINT i) { return &Adapter; }
static UINT wined3d_adapter_get_output_count(struct wined3d_adapter *a) { return 1; }
static struct wined3d_output *wined3d_adapter_get_output(struct wined3d_adapter *a, UINT i) { return &Output; }
static struct wined3d_adapter *wined3d_output_get_adapter(struct wined3d_output *o) { return o->adapter; }
#define wined3d_device_type_from_d3d(t) ((enum wined3d_device_type)(t))
#define wined3dformat_from_d3dformat(f) (f)
#define wined3d_bind_flags_from_d3d9_usage(u) 0
#define wined3d_bind_flags_from_d3d8_usage(u) 0
#define wined3d_multisample_type_from_d3d(t) ((enum wined3d_multisample_type)(t))
static HRESULT wined3d_check_device_type() { return D3D_OK; }
static HRESULT wined3d_check_device_format() { return D3D_OK; }
static HRESULT wined3d_check_device_multisample_type() { return D3D_OK; }
static HRESULT wined3d_check_depth_stencil_match() { return D3D_OK; }
static HRESULT wined3d_check_device_format_conversion() { return D3D_OK; }
static int IsWindow(void *p) { return 1; }
static void setup_fpu(void) {}
#define InitializeSRWLock(p) ((void)0)
static void d3d9_caps_from_wined3dcaps() {}
static void d3dcaps_from_wined3dcaps() {}
static void Expect(const char *what, int ok) { cases++; if (!ok || locked) { failures++; printf("FAIL %s\n", what); } }
'''

CAPS = r'''
static HRESULT wined3d_get_device_caps(const struct wined3d_adapter *a, enum wined3d_device_type type, struct wined3d_caps *caps)
{
    memset(caps, 0, sizeof(*caps));
    caps->DeviceType = type == WINED3D_DEVICE_TYPE_HAL ? WINED3D_DEVICE_TYPE_HAL : WINED3D_DEVICE_TYPE_REF;
    adapter_no3d_get_wined3d_caps(a, caps);
    return D3D_OK;
}
#define DDRAW_NO3D 8
struct ddraw { struct wined3d *wined3d; struct wined3d_adapter *wined3d_adapter; DWORD flags; int hal, surface_list, d3ddevice_list; };
static void ddraw_init_hal(struct ddraw *ddraw) { ddraw->hal = 1; }
#define list_init(p) (*(p) = 0)
#define DD_OK 0
static HRESULT decide(struct ddraw *ddraw, enum wined3d_device_type device_type)
{
    struct wined3d_caps caps;
    HRESULT hr;
@DDRAW_CAPS@
@DDRAW_HAL@
    return DD_OK;
}
#define E_FAIL -1
'''

RUNTIME = r'''
@STRUCT@
static const int d3d@V@_vtbl;
#define impl_from_@IFACE@(p) ((struct d3d@V@ *)(p))
@BODY@
#undef IDirect3DDevice
struct d3d@V@_device { UINT adapter_ordinal, refcount, ref; void *wined3d_device; int device_parent; struct { void *entries; UINT table_size; } handle_table; int dxva_overlay_lock; };
static HRESULT create@V@(struct d3d@V@ *parent, UINT adapter, D3DDEVTYPE device_type)
{
    struct d3d@V@_device Device = {0}, *device = &Device;
    struct wined3d *wined3d = parent->wined3d;
    struct { void *hDeviceWindow; } Parameters = {0}, *parameters = &Parameters;
    struct wined3d_adapter *wined3d_adapter;
    struct wined3d_output *wined3d_output;
    static const int feature_levels[1];
    DWORD flags = D3DCREATE_SOFTWARE_VERTEXPROCESSING, vertex_processing;
    UINT output_idx;
    void *focus_window = NULL, *mode = NULL;
    HRESULT hr;
#define D3D8_INITIAL_HANDLE_TABLE_SIZE 64
@CREATE@
    wined3d_mutex_unlock();
    free(device->handle_table.entries);
    return D3D_OK;
}
static void test@V@(int wddm)
{
    struct d3d@V@ d = {0}; @IFACE@ *p = (void *)&d; D3DCAPS@V@ caps; HRESULT hal = wddm ? D3D_OK : D3DERR_NOTAVAILABLE; UINT type;
    Adapter.kmt_adapter = wddm;
    Expect("Direct3D @V@ starts", d3d@V@_init(&d@INIT@));
    for (type = D3DDEVTYPE_HAL; type <= D3DDEVTYPE_NULLREF; type++)
    {
        HRESULT want = type == D3DDEVTYPE_HAL ? hal : D3D_OK;
        Expect("device caps @V@", d3d@V@_GetDeviceCaps(p, 0, type, &caps) == want);
        Expect("device type @V@", d3d@V@_CheckDeviceType(p, 0, type, D3DFMT_X8R8G8B8, D3DFMT_X8R8G8B8, TRUE) == want);
        Expect("device format @V@", d3d@V@_CheckDeviceFormat(p, 0, type, D3DFMT_X8R8G8B8, 0, D3DRTYPE_TEXTURE, D3DFMT_X8R8G8B8) == want);
        Expect("multisample type @V@", d3d@V@_CheckDeviceMultiSampleType(p, 0, type, D3DFMT_X8R8G8B8, TRUE, 0@LEVELS@) == want);
        Expect("depth match @V@", d3d@V@_CheckDepthStencilMatch(p, 0, type, D3DFMT_X8R8G8B8, D3DFMT_X8R8G8B8, 75) == want);
@CONVERSION@
        if (type == D3DDEVTYPE_SW) continue;
        created = 0;
        Expect("create @V@", create@V@(&d, 0, type) == want && created == (want == D3D_OK));
    }
    Expect("a bad adapter is an invalid call @V@", d3d@V@_GetDeviceCaps(p, 1, D3DDEVTYPE_HAL, &caps) == D3DERR_INVALIDCALL &&
           create@V@(&d, 1, D3DDEVTYPE_HAL) == D3DERR_INVALIDCALL);
    free(d.wined3d_outputs);
}
'''

MAIN = r'''
int main(void)
{
    struct ddraw d = { &Wined3d, &Adapter };
    setvbuf(stdout, NULL, _IONBF, 0);
    Adapter.kmt_adapter = 0;
    Expect("ddraw uses the display driver without a WDDM adapter", decide(&d, WINED3D_DEVICE_TYPE_HAL) == DD_OK && (d.flags & DDRAW_NO3D) && d.hal);
    d.flags = d.hal = 0;
    Expect("ddraw emulation does not use the display driver", decide(&d, WINED3D_DEVICE_TYPE_REF) == DD_OK && !d.hal);
    Adapter.kmt_adapter = 1; d.flags = d.hal = 0;
    Expect("ddraw keeps its route with a WDDM adapter", decide(&d, WINED3D_DEVICE_TYPE_HAL) == DD_OK && !d.flags && !d.hal);
    test9(0); test9(1); test8(0); test8(1);
    printf("%d cases, %d failures\n", cases, failures);
    return failures != 0;
}
'''

xddm = (wine / 'wined3d/reactos_xddm.h').read_text().replace('#pragma once', '#define SIZE_T size_t')
text = PRELUDE + 'static HRESULT wined3d_device_create(struct wined3d *w, struct wined3d_adapter *a, ...) { created++; return D3D_OK; }\n'
text += xddm + function('wined3d/directx.c', 'adapter_no3d_get_wined3d_caps')
text += '#define E_FAIL -1\n' + CAPS.replace('#define E_FAIL -1\n', '') \
    .replace('@DDRAW_CAPS@', between('ddraw/ddraw.c', '    if (FAILED(hr = wined3d_get_device_caps(ddraw->wined3d_adapter, device_type', '    if (FAILED(hr = wined3d_device_create(ddraw->wined3d')) \
    .replace('@DDRAW_HAL@', between('ddraw/ddraw.c', '    if ((ddraw->flags & DDRAW_NO3D) && device_type == WINED3D_DEVICE_TYPE_HAL)\n', '    return DD_OK;\n'))
for version in (9, 8):
    structure, body, create = runtime(version)
    conversion = '        Expect("conversion 9", d3d9_CheckDeviceFormatConversion(p, 0, type, D3DFMT_X8R8G8B8, D3DFMT_R5G6B5) == want);'
    text += RUNTIME.replace('@STRUCT@', structure).replace('@BODY@', body).replace('@CREATE@', create) \
        .replace('@INIT@', ', FALSE, FALSE' if version == 9 else '').replace('@LEVELS@', ', NULL' if version == 9 else '') \
        .replace('@CONVERSION@', conversion if version == 9 else '').replace('@IFACE@', 'IDirect3D9Ex' if version == 9 else 'IDirect3D8') \
        .replace('@V@', str(version))
text += MAIN

with tempfile.TemporaryDirectory() as directory:
    source = pathlib.Path(directory) / 'test.c'
    program = pathlib.Path(directory) / 'test'
    source.write_text(text)
    build = subprocess.run([args.cc, '-std=gnu11', '-w', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover', str(source), '-o', str(program)])
    sys.exit(build.returncode or subprocess.run([str(program)]).returncode)
