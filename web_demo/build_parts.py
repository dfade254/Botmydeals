import pathlib
P = pathlib.Path(__file__).parent / 'parts'
head = (P/'head.html').read_text(); body = (P/'body.html').read_text(); ui = (P/'ui.js').read_text()
a = (P/'engine.js').read_text()
out = head + body + '\n<script type="application/json" id="avatarData">/*AVATAR*/</script>\n<script type="application/json" id="narrationData">/*NARRATION*/</script>\n<script type="application/json" id="serverConfig">/*SERVER*/</script>\n<script>\n' + a + ui + '</script>\n</body>\n</html>\n'
(pathlib.Path(__file__).parent/'index.template.html').write_text(out)
print('template', len(out))
