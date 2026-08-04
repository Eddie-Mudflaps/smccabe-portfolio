import React from 'react'
import { motion } from 'framer-motion'

// ============================================================
// MOBILE-FRIENDLY PORTFOLIO
// Clean, fast, retro-styled — same aesthetic, no WebGL
// ============================================================

const projects = [
  {
    title: 'Synthesizer & Drum Machine',
    description: 'Interactive web-based audio synthesis — oscillators, sequencer, effects chain.',
    link: 'https://synth.smccabe-marketing.com',
    tag: 'Web Audio',
  },
  {
    title: 'Personal Dashboard',
    description: 'IoT hub and personal command center — real-time data, device control.',
    link: 'https://dash.smccabe-marketing.com',
    tag: 'IoT',
  },
  {
    title: 'Media Library',
    description: 'Organized, searchable archive of creative work — images, video, documents.',
    link: 'https://media.smccabe-marketing.com',
    tag: 'Full Stack',
  },
]

const skills = [
  'Creative Direction', 'Visual Design', 'Image Generation',
  'Video Production', 'Three.js / WebGL', 'React',
  'Node.js', 'Docker', 'AI Workflows',
]

function MobileHome() {
  return (
    <div className="min-h-screen bg-retro-midnight text-retro-cream font-body">
      {/* Header */}
      <header className="px-6 pt-12 pb-8 border-b border-retro-brass/20">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
        >
          <p className="font-mono text-retro-brass text-xs tracking-[0.3em] uppercase mb-3">
            Portfolio
          </p>
          <h1 className="font-display text-4xl font-bold text-retro-cream mb-3">
            Sean McCabe
          </h1>
          <p className="text-retro-cream/60 text-lg leading-relaxed max-w-md">
            Designer & creative technologist building at the intersection of
            aesthetics and engineering.
          </p>
        </motion.div>

        {/* Link to 3D version */}
        <motion.a
          href="/"
          className="inline-flex items-center gap-2 mt-5 px-4 py-2 border border-retro-brass/40 rounded text-retro-brass font-mono text-xs tracking-wider hover:bg-retro-brass/10 transition-colors"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
        >
          <span>&#9670;</span> VIEW 3D EXPERIENCE
        </motion.a>
      </header>

      {/* Projects */}
      <section className="px-6 py-10">
        <h2 className="font-mono text-xs text-retro-brass/60 tracking-[0.3em] uppercase mb-6">
          Projects
        </h2>
        <div className="space-y-6">
          {projects.map((project, i) => (
            <motion.a
              key={project.title}
              href={project.link}
              className="block p-5 rounded-lg border border-retro-brass/15 hover:border-retro-brass/40 transition-all group"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 + i * 0.1 }}
            >
              <div className="flex items-start justify-between mb-2">
                <h3 className="font-display text-xl font-semibold text-retro-cream group-hover:text-retro-brass transition-colors">
                  {project.title}
                </h3>
                <span className="font-mono text-[10px] text-retro-crt/60 border border-retro-crt/20 px-2 py-0.5 rounded shrink-0 ml-3">
                  {project.tag}
                </span>
              </div>
              <p className="text-retro-cream/50 text-sm leading-relaxed">
                {project.description}
              </p>
            </motion.a>
          ))}
        </div>
      </section>

      {/* Skills */}
      <section className="px-6 py-10 border-t border-retro-brass/10">
        <h2 className="font-mono text-xs text-retro-brass/60 tracking-[0.3em] uppercase mb-6">
          Capabilities
        </h2>
        <div className="flex flex-wrap gap-2">
          {skills.map((skill, i) => (
            <motion.span
              key={skill}
              className="px-3 py-1.5 rounded-full border border-retro-brass/20 text-retro-cream/70 font-mono text-xs"
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.3 + i * 0.05 }}
            >
              {skill}
            </motion.span>
          ))}
        </div>
      </section>

      {/* Contact */}
      <section className="px-6 py-10 border-t border-retro-brass/10">
        <h2 className="font-mono text-xs text-retro-brass/60 tracking-[0.3em] uppercase mb-4">
          Contact
        </h2>
        <a
          href="mailto:seanmccabedesign@gmail.com"
          className="inline-block font-mono text-retro-brass hover:text-retro-copper transition-colors"
        >
          seanmccabedesign@gmail.com
        </a>
      </section>

      {/* Footer */}
      <footer className="px-6 py-6 text-center border-t border-retro-brass/10">
        <p className="font-mono text-[10px] text-retro-cream/20 tracking-widest">
          &copy; {new Date().getFullYear()} SEAN McCABE
        </p>
      </footer>
    </div>
  )
}

export default MobileHome
