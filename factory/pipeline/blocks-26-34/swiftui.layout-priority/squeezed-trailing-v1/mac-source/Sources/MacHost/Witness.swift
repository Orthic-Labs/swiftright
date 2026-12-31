#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_trailing: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: .infinity, alignment: .trailing) }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: .infinity, alignment: .trailing) }.frame(width: 170, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: .infinity, alignment: .trailing) }.frame(width: 120, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: 80, alignment: .trailing) }.frame(width: 240, height: 23, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
    }
}
