# SPDX-License-Identifier: GPL-2.0-only
"""Adapt the IPU7 sync approach described by Christian Murphy, 24 Aug 2026.
https://lists.openwall.net/linux-kernel/2026/08/24/2233
Only for the Ubuntu source package checked by build.sh.
"""
import re,sys
from pathlib import Path
def edit(source):
    if 'ipu7_dma_sync_sgtable(' in source or '.buf_finish' in source:
        raise ValueError('Already synchronized or unexpected queue implementation')
    def once(pattern,new):
        nonlocal source
        matches=list(re.finditer(pattern,source,re.M))
        if len(matches)!=1: raise ValueError(f'Expected one match for {pattern!r}, got {len(matches)}')
        m=matches[0]
        source=source[:m.start()]+new(m)+source[m.end():]
    # IPU7 flushes every original SG entry via a permanent page mapping.
    once(r'^\s*ret\s*=\s*ipu7_dma_map_sgtable\(isys->adev, sg, DMA_TO_DEVICE, 0\);',lambda m: """
	{
		struct scatterlist *entry;
		unsigned int index;

		if (!sg || !sg->sgl || !sg->orig_nents)
			return -EINVAL;
		for_each_sg(sg->sgl, entry, sg->orig_nents, index) {
			struct page *p = sg_page(entry);

			if (!p || PageHighMem(p))
				return -EFAULT;
		}
	}
"""+m[0])
    once(r'^static int ipu7_isys_buf_prepare\(struct vb2_buffer \*vb\)',lambda m:"""
/* Keep both CPU-to-device and device-to-CPU handoffs coherent. */
static void x1_capture_sync(struct vb2_buffer *buffer)
{
	struct ipu7_isys *owner = vb2_get_drv_priv(buffer->vb2_queue);

	ipu7_dma_sync_sgtable(owner->adev, vb2_dma_sg_plane_desc(buffer, 0));
}

"""+m[0])
    once(r'^\s*vb2_set_plane_payload\(vb, 0, bytesperline \* height\);', lambda m:m[0]+"\n\tx1_capture_sync(vb);")
    once(r'^\s*\.buf_prepare\s*=\s*ipu7_isys_buf_prepare,',lambda m:m[0]+"\n\t.buf_finish = x1_capture_sync,")
    return source
if __name__=='__main__':
    p=Path(sys.argv[1])
    p.write_text(edit(p.read_text()))
