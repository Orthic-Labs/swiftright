#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_segments: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 2) { Button(action: {}) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.red } }.buttonStyle(.plain).layoutPriority(2); Button(action: {}) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.blue } }.buttonStyle(.plain).layoutPriority(15); Button(action: {}) { Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.green } }.buttonStyle(.plain).layoutPriority(12) }.frame(width: 240, height: 31, alignment: .leading)
            HStack(spacing: 2) { Button(action: {}) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.red } }.buttonStyle(.plain).layoutPriority(2); Button(action: {}) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.blue } }.buttonStyle(.plain).layoutPriority(15); Button(action: {}) { Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.green } }.buttonStyle(.plain).layoutPriority(12) }.frame(width: 170, height: 31, alignment: .leading)
            HStack(spacing: 2) { Button(action: {}) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.red } }.buttonStyle(.plain).layoutPriority(2); Button(action: {}) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.blue } }.buttonStyle(.plain).layoutPriority(15); Button(action: {}) { Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.green } }.buttonStyle(.plain).layoutPriority(12) }.frame(width: 130, height: 31, alignment: .leading)
            HStack(spacing: 2) { Button(action: {}) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.red } }.buttonStyle(.plain).layoutPriority(15); Button(action: {}) { Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.blue } }.buttonStyle(.plain).layoutPriority(12); Button(action: {}) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.green } }.buttonStyle(.plain).layoutPriority(2); Button(action: {}) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).padding(.horizontal, 12).padding(.vertical, 5).overlay { Color.orange } }.buttonStyle(.plain).layoutPriority(15) }.frame(width: 200, height: 31, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
    }
}
