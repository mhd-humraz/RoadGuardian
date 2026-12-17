import { useEffect, useRef } from 'react'
import { BusFront, CarFront, Motorbike, Truck, X } from 'lucide-react'

export const classes = {
  car: { title: 'Cars', color: '#0bb4a3', line: '#15e1c3', icon: CarFront },
  motorcycle: { title: 'Motorcycles', color: '#4085ed', line: '#55a2ff', icon: Motorbike },
  bus: { title: 'Buses', color: '#f5a82c', line: '#ffbb38', icon: BusFront },
  truck: { title: 'Trucks', color: '#9271e9', line: '#b898ff', icon: Truck },
}

export function clock(sec, digits = 2) {
  const whole = Math.floor(sec / 60)
  const seconds = (sec % 60).toFixed(digits)
  return String(whole).padStart(2, '0') + ':' + seconds.padStart(3 + digits, '0')
}

export function Vehicle({ label, plural = false }) {
  const { title, icon: Icon, color } = classes[label]
  return (
    <span className="vehicle">
      <span className="vehicle-icon" style={{ color }}>
        <Icon size={19} />
      </span>
      {plural ? title : label}
    </span>
  )
}

export function Modal({ title, close, children, locked = false }) {
  const ref = useRef(null)
  useEffect(() => {
    const d = ref.current
    d.showModal()
    return () => d.close()
  }, [])
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        if (locked) e.preventDefault()
        else close()
      }}
      aria-label={title}
    >
      <div className="panel-head">
        <h2>{title}</h2>
        <button className="icon-button" aria-label="Close dialog" disabled={locked} onClick={close}>
          <X size={19} />
        </button>
      </div>
      <div className="modal-body">{children}</div>
    </dialog>
  )
}
