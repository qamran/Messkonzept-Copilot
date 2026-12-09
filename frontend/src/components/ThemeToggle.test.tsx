import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { THEME_KEY } from '@/lib/theme'

import { ThemeToggle } from './ThemeToggle'

const html = () => document.documentElement

beforeEach(() => {
  localStorage.clear()
  html().classList.add('dark') // what the pre-paint script in index.html does
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  html().classList.remove('dark')
  localStorage.clear()
})

describe('ThemeToggle (MKC-595.1)', () => {
  it('starts dark by default and offers the light theme', () => {
    render(<ThemeToggle />)

    expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeInTheDocument()
    expect(html()).toHaveClass('dark')
  })

  it('switches to light on a click and stores the choice', async () => {
    render(<ThemeToggle />)

    await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))

    expect(html()).not.toHaveClass('dark')
    expect(localStorage.getItem(THEME_KEY)).toBe('light')
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })

  it('goes back to dark on a second click', async () => {
    render(<ThemeToggle />)

    await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))
    await userEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }))

    expect(html()).toHaveClass('dark')
    expect(localStorage.getItem(THEME_KEY)).toBe('dark')
  })

  it('starts light when light was stored', () => {
    localStorage.setItem(THEME_KEY, 'light')
    render(<ThemeToggle />)

    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })

  it('still switches when storage is blocked', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    render(<ThemeToggle />)

    await userEvent.click(screen.getByRole('button', { name: 'Switch to light theme' }))

    expect(html()).not.toHaveClass('dark')
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })
})
