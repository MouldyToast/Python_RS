(module
  (memory (export "memory") 1)

  ;; Return the first differing pixel, or width for an unchanged row.
  (func $first (param $current i32) (param $previous i32) (param $width i32) (result i32)
    (local $index i32) (local $byte i32) (local $mask i32)
    (block $tail
      (loop $vectors
        (br_if $tail (i32.gt_u (i32.add (local.get $index) (i32.const 4)) (local.get $width)))
        (local.set $byte (i32.shl (local.get $index) (i32.const 2)))
        (local.set $mask
          (i32x4.bitmask
            (i32x4.ne
              (v128.load (i32.add (local.get $current) (local.get $byte)))
              (v128.load (i32.add (local.get $previous) (local.get $byte))))))
        (if (local.get $mask)
          (then (return (i32.add (local.get $index) (i32.ctz (local.get $mask))))))
        (local.set $index (i32.add (local.get $index) (i32.const 4)))
        (br $vectors)))
    (block $same
      (loop $pixels
        (br_if $same (i32.ge_u (local.get $index) (local.get $width)))
        (local.set $byte (i32.shl (local.get $index) (i32.const 2)))
        (if (i32.ne
              (i32.load (i32.add (local.get $current) (local.get $byte)))
              (i32.load (i32.add (local.get $previous) (local.get $byte))))
          (then (return (local.get $index))))
        (local.set $index (i32.add (local.get $index) (i32.const 1)))
        (br $pixels)))
    (local.get $width))

  ;; Scan backwards down to the first difference and return the exclusive right edge.
  (func $right (param $current i32) (param $previous i32) (param $width i32) (param $left i32) (result i32)
    (local $index i32) (local $byte i32) (local $mask i32)
    (local.set $index (local.get $width))
    (block $tail
      (loop $vectors
        (br_if $tail (i32.lt_u (local.get $index) (i32.add (local.get $left) (i32.const 4))))
        (local.set $index (i32.sub (local.get $index) (i32.const 4)))
        (local.set $byte (i32.shl (local.get $index) (i32.const 2)))
        (local.set $mask
          (i32x4.bitmask
            (i32x4.ne
              (v128.load (i32.add (local.get $current) (local.get $byte)))
              (v128.load (i32.add (local.get $previous) (local.get $byte))))))
        (if (local.get $mask)
          (then (return (i32.add (local.get $index) (i32.sub (i32.const 32) (i32.clz (local.get $mask)))))))
        (br $vectors)))
    (block $firstOnly
      (loop $pixels
        (br_if $firstOnly (i32.le_u (local.get $index) (local.get $left)))
        (local.set $index (i32.sub (local.get $index) (i32.const 1)))
        (local.set $byte (i32.shl (local.get $index) (i32.const 2)))
        (if (i32.ne
              (i32.load (i32.add (local.get $current) (local.get $byte)))
              (i32.load (i32.add (local.get $previous) (local.get $byte))))
          (then (return (i32.add (local.get $index) (i32.const 1)))))
        (br $pixels)))
    (i32.add (local.get $left) (i32.const 1)))

  ;; Pack the left and exclusive right edges as two unsigned 16-bit values.
  ;; The caller constrains width to fit and treats 0 as no change.
  (func (export "rowBounds") (param $current i32) (param $previous i32) (param $width i32) (result i32)
    (local $left i32)
    (local.set $left (call $first (local.get $current) (local.get $previous) (local.get $width)))
    (if (i32.eq (local.get $left) (local.get $width)) (then (return (i32.const 0))))
    (i32.or (i32.shl (local.get $left) (i32.const 16))
      (call $right (local.get $current) (local.get $previous) (local.get $width) (local.get $left)))))
