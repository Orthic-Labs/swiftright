#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_title_column: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 8) { VStack(alignment: .leading, spacing: 0) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1) }.frame(minWidth: 90, alignment: .leading).overlay { Color.red }; Text("Settings and preferences for the application").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.green } }.frame(width: 240, height: 38, alignment: .leading)
            HStack(spacing: 8) { VStack(alignment: .leading, spacing: 0) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1) }.frame(minWidth: 90, alignment: .leading).overlay { Color.red }; Text("Settings and preferences for the application").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.green } }.frame(width: 150, height: 38, alignment: .leading)
            HStack(spacing: 8) { VStack(alignment: .leading, spacing: 0) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1); Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1) }.frame(minWidth: 90, alignment: .leading).overlay { Color.red }; Text("Settings and preferences for the application").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.green } }.frame(width: 120, height: 38, alignment: .leading)
            HStack(spacing: 8) { VStack(alignment: .leading, spacing: 0) { Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1) }.frame(minWidth: 90, alignment: .leading).overlay { Color.red }; Color.green.frame(height: 15) }.frame(width: 150, height: 38, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
    }
}
