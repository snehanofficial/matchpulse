import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { VideoDropzone } from '../components/video/VideoDropzone'

describe('VideoDropzone', () => {
  it('renders upload prompt and file input', () => {
    const handleSelect = vi.fn()
    render(<VideoDropzone selectedFile={null} onFileSelect={handleSelect} />)

    expect(screen.getByText(/drag and drop match footage/i)).toBeTruthy()
    expect(screen.getByText(/select video file/i)).toBeTruthy()
  })

  it('rejects unsupported file extensions', () => {
    const handleSelect = vi.fn()
    const { container } = render(
      <VideoDropzone selectedFile={null} onFileSelect={handleSelect} />
    )

    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    const badFile = new File(['dummy'], 'document.pdf', { type: 'application/pdf' })

    fireEvent.change(input, { target: { files: [badFile] } })
    expect(handleSelect).not.toHaveBeenCalled()
    expect(screen.getByText(/unsupported file type/i)).toBeTruthy()
  })

  it('rejects empty (0 byte) files', () => {
    const handleSelect = vi.fn()
    const { container } = render(
      <VideoDropzone selectedFile={null} onFileSelect={handleSelect} />
    )

    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    const emptyFile = new File([], 'empty.mp4', { type: 'video/mp4' })

    fireEvent.change(input, { target: { files: [emptyFile] } })
    expect(handleSelect).not.toHaveBeenCalled()
    expect(screen.getByText(/selected file is empty/i)).toBeTruthy()
  })

  it('accepts valid video files and displays metadata', () => {
    const handleSelect = vi.fn()
    const validFile = new File(['valid-video-bytes'], 'match_sample.mp4', {
      type: 'video/mp4',
    })

    const { rerender } = render(
      <VideoDropzone selectedFile={null} onFileSelect={handleSelect} />
    )

    // Simulate parent state receiving the valid file
    rerender(<VideoDropzone selectedFile={validFile} onFileSelect={handleSelect} />)

    expect(screen.getByText('match_sample.mp4')).toBeTruthy()
    expect(screen.getByLabelText(/remove selected file/i)).toBeTruthy()
  })
})
