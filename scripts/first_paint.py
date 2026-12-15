# TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
"""Project the saved timber meshes for a compact opening diagram.

The engineering meshes are always read-only. Tiny holes and subpixel edges
are simplified only in the static, non-measuring SVG.
"""
import re
import numpy as np
import shapely as geo


def frame_drawing(model):
    """Orthographic projection with hidden surfaces removed at build time."""
    angle, pitch = 0.58, 0.43
    eye = np.array([np.sin(angle)*np.cos(pitch), np.sin(pitch),
                    np.cos(angle)*np.cos(pitch)])
    right = np.array([np.cos(angle), 0, -np.sin(angle)])
    basis = np.stack((right, -np.cross(eye, right), eye), axis=1)
    palette = {g['id']: bytes.fromhex(g['color'][1:]) for g in model['groups']}
    light = np.array([-.4, .8, .5])
    faces, planes, colors = [], [], []
    for part in model['parts']:
        if not part.get('is_timber') or part.get('temporary') or not part.get('stock_frame'):
            continue
        projected = np.asarray(part['vertices']) @ basis * 100
        triangles = projected[np.asarray(part['triangles'])]
        a, b, c = triangles.transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        front = cross[:, 2] < -0.002
        # z = Ax + By + C gives the true depth throughout each projected face.
        normals = cross[front] / -cross[front, 2:3]
        offsets = -np.sum(normals * a[front], axis=1)
        equations = np.column_stack((normals[:, :2], offsets)).round(5)
        flat, group = np.unique(equations, axis=0, return_inverse=True)
        group = group.ravel()
        polygons = geo.polygons(triangles[front, :, :2])
        areas = geo.area(polygons)
        for i in np.flatnonzero(np.bincount(group, weights=areas) > 2):
            surface = geo.union_all(polygons[group == i], grid_size=.04)
            if surface.is_empty:
                continue
            normal = basis @ np.array([-flat[i,0], -flat[i,1], 1.])
            intensity = .63 + .53 * max(0, (normal @ light) / np.linalg.norm(normal))
            base = palette[part['group']]
            colors.append(bytes(min(255, round((c*.72+71)*intensity)) for c in base).hex())
            planes.append(flat[i])
            faces.append(surface)
    if not faces:
        raise ValueError('Opening drawing requires real frame members')
    tree = geo.STRtree(faces)
    planes = np.asarray(planes)
    paths = {}
    left, top, right, bottom = geo.total_bounds(faces)
    width, height = int(np.ceil(right-left))+12, int(np.ceil(bottom-top))+12
    for i, surface in enumerate(faces):
        candidates = tree.query(surface, predicate='intersects')
        candidates = candidates[candidates != i]
        overlaps = geo.intersection(surface, tree.geometries[candidates])
        inside = geo.area(overlaps) > .02
        samples = geo.point_on_surface(overlaps[inside])
        xyz = np.column_stack((geo.get_x(samples), geo.get_y(samples), np.ones(len(samples))))
        delta = planes[candidates[inside]] - planes[i]
        closer = candidates[inside][np.sum(xyz*delta, axis=1) > .01]
        if len(closer):
            surface = geo.difference(surface, geo.union_all(tree.geometries[closer]), grid_size=.04)
        for piece in geo.get_parts(geo.set_precision(surface, 1)):
            if piece.area < 2 or piece.geom_type != 'Polygon':
                continue
            for ring in [piece.exterior, *piece.interiors]:
                if geo.Polygon(ring).area < 2:
                    continue
                xy = np.asarray(ring.simplify(.66).coords)[:-1] - [left-6, top-6]
                points = ' '.join(map(str, np.rint(xy).astype(int).ravel()))
                paths.setdefault(colors[i], []).append(f'M{points}Z')
    body = ''.join(f'<path fill="#{c}" d="{"".join(rows)}"/>' for c, rows in paths.items())
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
           f'width="{width}" height="{height}" stroke="#392f29" stroke-width="1.15" '
           f'stroke-linejoin="round" fill-rule="evenodd">{body}</svg>')
    return svg, width, height


def split_viewer(html, runtime, asset, model, encode):
    """Keep the header, loading drawing and CSS independent of the full runtime."""
    drawing, width, height = frame_drawing(model)
    preview = asset('frame-preview', drawing, 'svg')
    first = html.index('<main class="layout">')
    last = html.index('<script type="application/json" id="continuation-verification">', first)
    controls = html[first:last].strip()
    # All controls are trusted build-time markup. Never include model or user input.
    assert '<script' not in controls.lower() and controls.count('id="scene"') == 1
    controls = re.sub(r'<!-- TIMESTAMP (?:START|END).*?-->', '', controls, flags=re.S)
    # Run once in the deferred script, before data hydration or viewer setup.
    install = ("document.getElementById('firstView').insertAdjacentHTML('afterend',"
               + encode(controls) + ");\n")
    # Only remove complete revision comment lines, never string literals.
    runtime = re.sub(r'^[ \t]*// TIMESTAMP (?:START|END)[^\n]*\n', '', runtime, flags=re.M)
    # Only the hosted build owns the initial drawing. The audited offline template
    # and all geometry remain byte identical to the original publication.
    hooks = {
        'function finishRender(){': """function finishRender(){
  const firstView=document.getElementById('firstView');
  if(firstView){
    firstView.remove();
    globalThis.performance?.mark?.('octagon-first-drawing');
  }""",
        "if(status)status.textContent='The model could not start. Reload to try again. '+error.message;":
            "if(status)status.textContent='The model could not start. Reload to try again. '+error.message;"
            "OctagonSiteLoader.showError(error);",
        'function detailError(error){':
            "function detailError(error){if(document.getElementById('firstView'))OctagonSiteLoader.showError(error);",
    }
    for marker, replacement in hooks.items():
        assert runtime.count(marker) == 1, 'Missing first paint hook: ' + marker
        runtime = runtime.replace(marker, replacement)
    runtime = install + runtime
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
    # Inline the generated vector untouched. Keep spaces in the point lists
    # so HTTP compression can reuse repeated coordinates.
    from urllib.parse import quote
    uri = 'data:image/svg+xml,' + quote(drawing, safe=" =/.:,-")
    shell = (f'<div id="firstView"><img src="{uri}" fetchpriority="high" '
             f'width="{width}" height="{height}" alt="Timber frame and cupola in the saved design">'
             '<span id="firstViewStatus" role="status">Frame preview · Loading the 3D model…</span>'
             '<noscript>Enable JavaScript for the interactive model.</noscript></div>\n')
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
    html = html[:first] + shell + html[last:]
    html = html.replace('id="modelRevisionBadge">Proposed step-lap',
                        'id="modelRevisionBadge">Saved frame preview')
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
    # No preload. Keep the standalone preview for byte verification.
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
    return html, runtime, preview


# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
def shell_styles(css):
    """Keep loading and toolbar rules in source order, including nested media."""
    wanted = (':root', '*', 'body', 'header', 'button', '.badge', '.header-actions',
              '.primary-button', '.quick-jumps', '.workspace-actions', '.porch-pair',
              '#porchSwitch', '#porchTop', '#toggleControls', '#firstView', '[hidden]')
    # The template contains plain style rules and media blocks. Keep a copy of
    # the complete sheet in the deferred viewer, including print and modal CSS.
    tokens = iter(re.split(r'([{}])', css))

    def rules():
        keep = []
        for selector in tokens:
            marker = next(tokens, None)
            if marker != '{':
                break
            selector = selector.strip()
            if selector.startswith('@media'):
                inner = rules()
                if inner:
                    keep.append(selector + '{' + inner + '}')
            else:
                value = next(tokens)
                assert next(tokens) == '}', 'Unexpected nested rule in viewer CSS'
                if selector.startswith(wanted) and not selector.startswith('body.plans-print'):
                    keep.append(selector + '{' + value + '}')
        return ''.join(keep)

    return rules()


def inline_styles(html, runtime, encode):
    """Style the visible header and preview before downloading editor controls."""
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
    styles = re.findall(r'<style>(.*?)</style>', html, re.S)
    css = re.sub(r'/\*.*?\*/', '', '\n'.join(styles), flags=re.S)
    css = '\n'.join(line.strip() for line in css.splitlines() if line.strip())
    css += (
        '#firstView{position:absolute;inset:var(--workspace-header) 0 0;z-index:8;'
        'display:flex;flex-direction:column;align-items:center;justify-content:center;'
        'gap:clamp(8px,3vh,30px);background:#f1f3ec;pointer-events:none}'
        '#firstView img{display:block;width:90%;height:72%;max-width:1040px;object-fit:contain}'
        '#firstViewStatus,#firstView noscript{font-size:.875rem;text-align:center;'
        'color:var(--ink);padding:.3rem .75rem;background:#fff;border-radius:.4rem}'
        '#firstView~main .viewport-stage>:not(canvas){visibility:hidden}'
    )
    html = re.sub(r'<style>.*?</style>', '', html, flags=re.S)
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
    early = shell_styles(css)
    assert '#firstView img{' in early and '#porchSwitch{' in early
    # Replace the temporary sheet synchronously in the control installation
    # task. No unstyled frame, duplicate selector precedence or extra request.
    first, rest = runtime.split('\n', 1)
    install = "document.getElementById('viewerStyles').textContent=" + encode(css) + ";"
    return (html.replace('</head>', '<style id="viewerStyles">'+early+'</style>\n</head>', 1),
            first+'\n'+install+'\n'+rest)
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
# TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
