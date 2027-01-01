export const modules = [
  {
    id: 'chat',
    title: 'AI Chat',
    label: 'Chat',
    description: 'Interact with local and cloud AI models.',
  },
  {
    id: 'memory',
    title: 'Memory Management',
    label: 'Memory',
    description: 'Manage persistent facts, preferences and notes.',
  },
  {
    id: 'knowledge',
    title: 'Knowledge Base',
    label: 'Knowledge',
    description: 'Manage documents, retrieval and source citations.',
  },
  {
    id: 'agents',
    title: 'AI Agents',
    label: 'Agents',
    description: 'Manage agent tasks and tool execution.',
  },
  {
    id: 'security',
    title: 'Security',
    label: 'Security',
    description: 'Review privacy and security controls.',
  },
  {
    id: 'settings',
    title: 'Settings',
    label: 'Settings',
    description: 'Configure the AQL AI workspace.',
  },
] as const

export type ModuleId = (typeof modules)[number]['id']
