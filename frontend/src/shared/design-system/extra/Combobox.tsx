import {
  autoUpdate,
  flip,
  FloatingPortal,
  offset,
  shift,
  size,
  useDismiss,
  useFloating,
  useInteractions,
  useListNavigation,
  useRole
} from '@floating-ui/react'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Icon } from '../core/Icon'
import { Spinner } from '../core/Spinner'
import { useLayer } from '../internal/useLayer'
import { foldVietnamese } from './normalize'

export interface ComboboxProps<T> {
  value: T | null
  onChange: (value: T | null) => void
  options: T[]
  getLabel: (option: T) => string
  getKey: (option: T) => string | number
  /** Có thì lọc ở server: gọi sau 250 ms ngừng gõ, không lọc phía client */
  onSearch?: (query: string) => void
  loading?: boolean
  placeholder?: string
  emptyText?: string
  disabled?: boolean
  error?: boolean
  'aria-label'?: string
  /** Cho phép giữ chữ tự gõ không có trong gợi ý (thay AutoComplete): dùng cùng `text` và `onTextChange` */
  freeText?: boolean
  /** Chữ đang có trong ô ở chế độ freeText */
  text?: string
  onTextChange?: (text: string) => void
}

const SEARCH_DEBOUNCE_MS = 250

export function Combobox<T>({
  value,
  onChange,
  options,
  getLabel,
  getKey,
  onSearch,
  loading = false,
  placeholder,
  emptyText = 'Không có kết quả phù hợp',
  disabled,
  error,
  'aria-label': ariaLabel,
  freeText = false,
  text = '',
  onTextChange
}: ComboboxProps<T>) {
  const [open, setOpen] = useState(false)
  // null = không gõ: ô hiển thị nhãn của giá trị đang chọn
  const [query, setQuery] = useState<string | null>(null)
  const [activeIndex, setActiveIndex] = useState<number | null>(null)
  // Có onSearch: vừa gõ, chưa hết 250 ms chờ thì danh sách đang có là kết quả của chữ cũ
  const [pending, setPending] = useState(false)
  const listRef = useRef<Array<HTMLElement | null>>([])

  const { refs, floatingStyles, context } = useFloating({
    open,
    onOpenChange: (o) => {
      setOpen(o)
      if (!o) setQuery(null)
    },
    placement: 'bottom-start',
    middleware: [
      offset(4),
      flip({ padding: 8 }),
      shift({ padding: 8 }),
      size({
        apply({ rects, elements }) {
          elements.floating.style.minWidth = `${rects.reference.width}px`
        }
      })
    ],
    whileElementsMounted: autoUpdate
  })
  const { getReferenceProps, getFloatingProps, getItemProps } = useInteractions([
    useRole(context, { role: 'listbox' }),
    useDismiss(context, { escapeKey: false }),
    useListNavigation(context, { listRef, activeIndex, onNavigate: setActiveIndex, virtual: true, loop: true })
  ])
  useLayer(open, () => {
    setOpen(false)
    setQuery(null)
  })

  const searchRef = useRef(onSearch)
  searchRef.current = onSearch
  useEffect(() => {
    if (query === null || !searchRef.current) {
      setPending(false)
      return
    }
    const t = setTimeout(() => {
      setPending(false)
      searchRef.current?.(query)
    }, SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(t)
  }, [query])

  // Người dùng vừa gõ mà server chưa trả kết quả mới: không hiện gợi ý cũ để Enter/mũi tên không chọn nhầm
  const searching = Boolean(onSearch) && query !== null && (pending || loading)
  const folded = foldVietnamese(query ?? '')
  const visible = searching
    ? []
    : onSearch || !folded
      ? options
      : options.filter((o) => foldVietnamese(getLabel(o)).includes(folded))

  const choose = (o: T) => {
    onChange(o)
    if (freeText) onTextChange?.(getLabel(o))
    setQuery(null)
    setOpen(false)
    setActiveIndex(null)
  }

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && open && activeIndex !== null && visible[activeIndex]) {
      e.preventDefault()
      choose(visible[activeIndex])
    }
  }

  return (
    <>
      <div
        ref={refs.setReference}
        className={['sb-input', error && 'sb-input--error', disabled && 'sb-input--disabled'].filter(Boolean).join(' ')}
      >
        <input
          className='sb-input__control'
          {...getReferenceProps({
            value: query ?? (freeText ? text : value ? getLabel(value) : ''),
            placeholder,
            disabled,
            'aria-label': ariaLabel,
            'aria-invalid': error || undefined,
            'aria-autocomplete': 'list',
            onChange: (e) => {
              const typed = (e.target as HTMLInputElement).value
              setQuery(typed)
              if (freeText) onTextChange?.(typed)
              if (onSearch) setPending(true)
              setActiveIndex(null)
              setOpen(true)
              // Xóa trắng ô = bỏ chọn; chế độ freeText: gõ khác nhãn đã chọn cũng là bỏ chọn
              if ((typed === '' || freeText) && value !== null && typed !== getLabel(value)) onChange(null)
            },
            onFocus: () => setOpen(true),
            onClick: () => setOpen(true),
            // Rời ô (Tab, bấm chỗ khác): đóng danh sách và bỏ chữ gõ dở, ô hiện lại nhãn của giá trị đang chọn
            onBlur: () => {
              setOpen(false)
              setQuery(null)
              setActiveIndex(null)
            },
            onKeyDown
          })}
        />
        {loading ? <Spinner size={12} /> : <Icon name='down' size={11} className='sb-select__chev' />}
      </div>
      {open && (
        <FloatingPortal>
          <div ref={refs.setFloating} className='sb-float sb-listbox' style={floatingStyles} {...getFloatingProps()}>
            {visible.length === 0 ? (
              <div className='sb-listbox__empty'>{searching || loading ? 'Đang tìm…' : emptyText}</div>
            ) : (
              visible.map((o, i) => {
                const selected = value !== null && getKey(value) === getKey(o)
                return (
                  <div
                    key={getKey(o)}
                    role='option'
                    aria-selected={selected}
                    className={['sb-listbox__option', activeIndex === i && 'sb-listbox__option--active']
                      .filter(Boolean)
                      .join(' ')}
                    {...getItemProps({
                      ref: (node) => {
                        listRef.current[i] = node
                      },
                      // Giữ focus ở ô nhập khi bấm vào lựa chọn, để onBlur không đóng danh sách trước khi kịp chọn
                      onMouseDown: (e) => e.preventDefault(),
                      onClick: () => choose(o)
                    })}
                  >
                    {getLabel(o)}
                    {selected && <Icon name='check' size={12} />}
                  </div>
                )
              })
            )}
          </div>
        </FloatingPortal>
      )}
    </>
  )
}
