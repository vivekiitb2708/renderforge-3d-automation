"""Build a two-minute silent walkthrough from original Blender studies using FFmpeg."""
import os
from pathlib import Path
import subprocess
import tempfile

chapters = [
    ('The product spin', 'Start with one textured GLB.\nChoose a starting angle and\nrender a full rotation.', 'RF / 01    •    12 VIEW PROOF', 'spin'),
    ('Choose a finish', 'Keep the lens and controls.\nSwap only the material named\nBody to compare colourways.', 'ORANGE    /    COBALT    /    BRASS', 'finishes'),
    ('Plan the angles', 'Choose 12 views and start at\n330°. The next two frames\nland at 0° and 30°.', '330°      →      0°      →      30°', 'angles'),
    ('Set the scope', 'For three catalogue products\nin two finishes, plan six looks\nand 72 stills in total.', '6 × 12     /     72 PNG FILES', 'halo'),
    ('Review a model', 'Open the private desk with an\ninvitation. Attach one trusted\nGLB and describe the brief.', 'PILOT    /    ONE SAMPLE MODEL', 'solitaire'),
    ('Agree on a quote', 'The operator sets the terms.\nThe customer reviews the\nlatest revision before approval.', 'PROOF PAIR    /    TWO VIEWS', 'trilogy'),
    ('Test checkout', 'Use demo checkout to simulate\npayment. Save the test invoice.\nNo real money changes hands.', 'SANDBOX    /    USD 29 EXAMPLE', 'halo'),
    ('Queue the render', 'Queue one approved model.\nThe worker runs Blender and\nchecks the resulting PNGs.', 'PENDING    →    REVIEW', 'angles'),
    ('Inspect the frames', 'Look for clipped highlights,\nblur and noise. Inspect the\nstone and prongs at full size.', 'QUALITY    /    MANUAL REVIEW', 'solitaire'),
    ('Release the ZIP', 'The operator reviews both views.\nMark the order delivered to\nenable the private download.', 'REVIEW    →    DELIVERY', 'trilogy'),
    ('Pick a frame rate', 'At 24 frames per second a\nfour-second spin takes 96 views.\nThis preview uses 12 views.', 'PREVIEW    /    3 FPS', 'spin'),
    ('Try the pilot', 'Compare the three ring designs.\nSave a brief and record where\nthe workflow needs improvement.', 'RENDERFORGE    /    VIVEK VERMA', 'rings')
]


def run(*args):
    subprocess.run(['ffmpeg','-loglevel','error','-y',*args],check=True)


def build(root):
    fonts = Path(os.getenv('RF_FONTS','/usr/share/fonts/truetype/dejavu'))
    clips = []
    for index, (title, body, caption, source) in enumerate(chapters):
        def text(name, value, x, y, size, color, bold=False):
            path = root / name
            path.write_text(value,encoding='utf8')
            font = fonts / ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
            return (f'drawtext=fontfile={font}:textfile={path}:fontsize={size}:'
                    f'fontcolor={color}:x={x}:y={y}:line_spacing=10:expansion=none')
        if source == 'spin':
            inputs = ['-stream_loop','-1','-i','docs/sample.mp4']
        else:
            if source == 'finishes':
                files = []
                for i in range(3):
                    dst = root/f'cut{i}.png'
                    run('-i','docs/finishes.webp','-vf',f'crop=iw/3:ih:iw/3*{i}:0','-frames:v','1',str(dst))
                    files.append(dst)
            elif source == 'angles':
                files = [f'docs/frames/{i}.webp' for i in range(3)]
            elif source == 'rings':
                files = [f'docs/rings/{s}0.webp' for s in ['solitaire','halo','trilogy']]
            else:
                files = [f'docs/rings/{source}{i}.webp' for i in range(2)]
            for i, f in enumerate(files):
                run('-i',str(f),'-vf','scale=444:444','-frames:v','1',str(root/f'pic{i}.png'))
            if len(files)==2:
                (root/'pic2.png').unlink(missing_ok=True)
            inputs = ['-framerate',f'{len(files)}/10','-i',str(root/'pic%d.png')]
        filters = ['scale=444:444','fps=12','tpad=stop_mode=clone:stop_duration=10',
                   'pad=960:540:482:48:color=0x171818',
                   text('logo','///   RenderForge',38,48,23,'0xff7949',True),
                   text('n',f'{index+1:02}   /   12',38,153,15,'0xff9665'),
                   text('title',title,36,192,33,'white',True),
                   text('body',body,38,261,22,'0xd0d2cd'),
                   text('caption',caption,38,461,15,'0xff9665'),
                   f'drawbox=x=0:y=535:w={(index+1)*80}:h=5:color=0xff6939:t=fill','setsar=1']
        clip = root/f'chapter{index}.mp4'
        run(*inputs,'-vf',','.join(filters),'-frames:v','120','-an','-pix_fmt','yuv420p',
            '-c:v','libx264','-crf','24','-preset','fast',str(clip))
        clips.append(f"file '{clip.name}'")
    listing = root/'chapters.txt'
    listing.write_text('\n'.join(clips))
    run('-f','concat','-safe','0','-i',str(listing),'-c','copy','-movflags','+faststart','docs/demo.mp4')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        build(Path(temp))
