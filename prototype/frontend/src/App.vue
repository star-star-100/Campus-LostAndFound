<script>
// The same view is loaded by Vite and the portable offline host.
import desk from './desk.js'
import template from './screen.html?raw'
export default { ...desk, template }
</script>
